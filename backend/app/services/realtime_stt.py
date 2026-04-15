from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional

import websockets


def stable_partial_id(item_id: str, content_index: int) -> int:
    digest = hashlib.sha1(f"{item_id}:{content_index}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


@dataclass
class RealtimeTranscriptionCallbacks:
    on_partial: Callable[[str, str, int], Awaitable[None]]
    on_completed: Callable[[str, str], Awaitable[None]]
    on_error: Callable[[str], Awaitable[None]]


class OpenAIRealtimeTranscriptionSession:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        language: str = "en",
        prompt: str = "",
        callbacks: RealtimeTranscriptionCallbacks,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.language = language
        self.prompt = prompt
        self.callbacks = callbacks
        self._ws: websockets.WebSocketClientProtocol | None = None
        self._recv_task: asyncio.Task[None] | None = None
        self._started = False
        self._closed = False
        self._send_lock = asyncio.Lock()

    async def start(self) -> None:
        if self._started:
            return

        uri = f"wss://api.openai.com/v1/realtime?model={self.model}"
        self._ws = await websockets.connect(
            uri,
            extra_headers={
                "Authorization": f"Bearer {self.api_key}",
                "OpenAI-Beta": "realtime=v1",
            },
            ping_interval=20,
            ping_timeout=20,
        )
        await self._send(
            {
                "type": "session.update",
                "session": {
                    "type": "transcription",
                    "input_audio_format": "pcm16",
                    "input_audio_transcription": {
                        "model": self.model,
                        "prompt": self.prompt,
                        "language": self.language,
                    },
                    "turn_detection": {
                        "type": "server_vad",
                        "threshold": 0.5,
                        "prefix_padding_ms": 300,
                        "silence_duration_ms": 500,
                        "create_response": False,
                        "interrupt_response": False,
                    },
                    "input_audio_noise_reduction": {"type": "near_field"},
                    "include": ["item.input_audio_transcription.logprobs"],
                },
            }
        )
        self._recv_task = asyncio.create_task(self._recv_loop())
        self._started = True

    async def append_audio(self, pcm_bytes: bytes) -> None:
        if self._closed:
            return
        if not self._started:
            await self.start()
        payload = base64.b64encode(pcm_bytes).decode("ascii")
        await self._send({"type": "input_audio_buffer.append", "audio": payload})

    async def flush(self) -> None:
        if self._closed or not self._started:
            return
        await self._send({"type": "input_audio_buffer.commit"})

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if self._started:
                await self.flush()
            if self._ws is not None:
                await self._ws.close()
        finally:
            if self._recv_task is not None:
                self._recv_task.cancel()
            self._ws = None

    async def _send(self, payload: dict) -> None:
        if not self._ws:
            raise RuntimeError("Realtime transcription websocket is not connected")
        async with self._send_lock:
            await self._ws.send(json.dumps(payload))

    async def _recv_loop(self) -> None:
        assert self._ws is not None
        try:
            async for raw_message in self._ws:
                try:
                    event = json.loads(raw_message)
                except json.JSONDecodeError:
                    continue

                event_type = event.get("type")
                if event_type == "conversation.item.input_audio_transcription.delta":
                    item_id = event.get("item_id", "")
                    content_index = int(event.get("content_index", 0))
                    delta = event.get("delta", "")
                    if delta:
                        await self.callbacks.on_partial(item_id, delta, content_index)
                    continue

                if event_type == "conversation.item.input_audio_transcription.completed":
                    item_id = event.get("item_id", "")
                    transcript = event.get("transcript", "")
                    if transcript:
                        await self.callbacks.on_completed(item_id, transcript)
                    continue

                if event_type == "error":
                    message = event.get("error", {}).get("message") or event.get("message") or "Realtime STT error"
                    await self.callbacks.on_error(message)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - network fallback
            await self.callbacks.on_error(str(exc))
