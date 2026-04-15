from __future__ import annotations

import io
from functools import lru_cache

from app.core.config import get_settings
from app.services.realtime_stt import OpenAIRealtimeTranscriptionSession, RealtimeTranscriptionCallbacks


class STTProvider:
    def transcribe(self, audio_bytes: bytes) -> str:
        raise NotImplementedError

    def supports_streaming(self) -> bool:
        return False

    async def create_streaming_session(self, **kwargs):
        return None


class MockSTTProvider(STTProvider):
    def transcribe(self, audio_bytes: bytes) -> str:
        if len(audio_bytes) < 1024:
            return ""
        return "Live audio chunk received and transcribed."


class OpenAITranscriptionProvider(STTProvider):
    def __init__(self, api_key: str, model: str) -> None:
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key)
        self.model = model

    def transcribe(self, audio_bytes: bytes) -> str:
        if len(audio_bytes) < 1024:
            return ""

        try:
            audio_file = io.BytesIO(audio_bytes)
            audio_file.name = "chunk.webm"  # type: ignore[attr-defined]
            transcript = self.client.audio.transcriptions.create(
                model=self.model,
                file=audio_file,
            )
            return getattr(transcript, "text", "") or ""
        except Exception:
            return ""

    def supports_streaming(self) -> bool:
        return True

    async def create_streaming_session(self, **kwargs):
        callbacks = kwargs["callbacks"]
        prompt = kwargs.get("prompt", "")
        language = kwargs.get("language", "en")
        return OpenAIRealtimeTranscriptionSession(
            api_key=kwargs["api_key"],
            model=self.model,
            language=language,
            prompt=prompt,
            callbacks=callbacks,
        )


@lru_cache
def get_stt_provider() -> STTProvider:
    settings = get_settings()
    if settings.stt_provider == "openai" and settings.openai_api_key:
        return OpenAITranscriptionProvider(settings.openai_api_key, settings.stt_model)
    return MockSTTProvider()
