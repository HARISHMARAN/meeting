from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.database import get_engine
from app.models import AssistantEvent, Meeting, MeetingSummary, TranscriptSegment
from app.schemas.assistant import AssistantContext
from app.services.assistant import AssistantEngine
from app.services.context_builder import ContextBuilder
from app.services.realtime_stt import RealtimeTranscriptionCallbacks, stable_partial_id
from app.services.stt import get_stt_provider
from app.services.summary import SummaryGenerator
from app.services.transcript import TranscriptProcessor


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class MeetingRuntime:
    websockets: set[WebSocket] = field(default_factory=set)
    latest_text: str = ""
    audio_chunks: int = 0
    last_assistant_at: datetime | None = None
    partial_texts: dict[str, str] = field(default_factory=dict)
    transcript_session_started: bool = False


class SessionRuntimeManager:
    def __init__(self) -> None:
        self.runtime: dict[int, MeetingRuntime] = defaultdict(MeetingRuntime)
        self.transcript_processor = TranscriptProcessor()
        self.assistant_engine = AssistantEngine()
        self.summary_generator = SummaryGenerator()
        self.stt_provider = get_stt_provider()
        self.streaming_sessions: dict[int, Any] = {}

    def register_socket(self, meeting_id: int, websocket: WebSocket) -> None:
        self.runtime[meeting_id].websockets.add(websocket)

    def unregister_socket(self, meeting_id: int, websocket: WebSocket) -> None:
        if meeting_id in self.runtime:
            self.runtime[meeting_id].websockets.discard(websocket)

    async def broadcast(self, meeting_id: int, payload: dict) -> None:
        sockets = list(self.runtime[meeting_id].websockets)
        for socket in sockets:
            try:
                await socket.send_json(payload)
            except Exception:
                self.runtime[meeting_id].websockets.discard(socket)

    async def _broadcast_partial(self, meeting_id: int, item_id: str, delta: str, content_index: int) -> None:
        runtime = self.runtime[meeting_id]
        runtime.partial_texts[item_id] = runtime.partial_texts.get(item_id, "") + delta
        text = runtime.partial_texts[item_id]
        await self.broadcast(
            meeting_id,
            {
                "type": "transcript:partial",
                "segment": {
                    "id": stable_partial_id(item_id, content_index),
                    "meeting_id": meeting_id,
                    "speaker_label": "unknown",
                    "text": text,
                    "start_time_ms": 0,
                    "end_time_ms": 0,
                    "is_final": False,
                    "confidence": 0.6,
                    "created_at": utc_now().isoformat(),
                },
            },
        )

    async def _broadcast_completed(self, meeting_id: int, item_id: str, transcript: str) -> None:
        runtime = self.runtime[meeting_id]
        runtime.partial_texts.pop(item_id, None)
        await self.broadcast(
            meeting_id,
            {
                "type": "transcript:final",
                "segment": {
                    "id": stable_partial_id(item_id, 0),
                    "meeting_id": meeting_id,
                    "speaker_label": "unknown",
                    "text": transcript,
                    "start_time_ms": 0,
                    "end_time_ms": 0,
                    "is_final": True,
                    "confidence": 0.9,
                    "created_at": utc_now().isoformat(),
                },
            },
        )

    async def _process_completed_transcript(self, meeting_id: int, item_id: str, transcript: str) -> None:
        with Session(get_engine()) as session:
            meeting = session.get(Meeting, meeting_id)
            if not meeting:
                return
            segment = self.handle_transcript(session, meeting, transcript, is_final=True, speaker_label="unknown")
            if not segment:
                return
            await self._broadcast_completed(meeting_id, item_id, segment.text)
            assistant_event = await self.maybe_generate_assistant(session, meeting, "realtime_transcript_completed")
            await self.broadcast(
                meeting_id,
                {
                    "type": f"assistant:{assistant_event.event_type}",
                    "event": assistant_event.model_dump(),
                },
            )

    async def _ensure_streaming_session(self, meeting: Meeting) -> Any | None:
        if meeting.id in self.streaming_sessions:
            return self.streaming_sessions[meeting.id]
        if not self.stt_provider.supports_streaming():
            return None

        async def on_error(message: str) -> None:
            await self.broadcast(
                meeting.id,
                {
                    "type": "session:error",
                    "message": message,
                },
            )

        callbacks = RealtimeTranscriptionCallbacks(
            on_partial=lambda item_id, delta, content_index: self._broadcast_partial(
                meeting.id, item_id, delta, content_index
            ),
            on_completed=lambda item_id, transcript: self._process_completed_transcript(meeting.id, item_id, transcript),
            on_error=on_error,
        )
        try:
            session = await self.stt_provider.create_streaming_session(
                api_key=get_settings().openai_api_key,
                prompt=meeting.instruction_prompt,
                language="en",
                callbacks=callbacks,
            )
        except Exception:
            return None
        if session is None:
            return None
        self.streaming_sessions[meeting.id] = session
        await session.start()
        self.runtime[meeting.id].transcript_session_started = True
        return session

    def _meeting_segments(self, session: Session, meeting_id: int) -> list[TranscriptSegment]:
        statement = select(TranscriptSegment).where(TranscriptSegment.meeting_id == meeting_id).order_by(TranscriptSegment.created_at)
        return list(session.exec(statement).all())

    def _meeting_events(self, session: Session, meeting_id: int) -> list[AssistantEvent]:
        statement = select(AssistantEvent).where(AssistantEvent.meeting_id == meeting_id).order_by(AssistantEvent.created_at)
        return list(session.exec(statement).all())

    def handle_transcript(self, session: Session, meeting: Meeting, text: str, is_final: bool, speaker_label: str = "unknown") -> TranscriptSegment | None:
        normalized = self.transcript_processor.normalize(text)
        if not normalized:
            return None

        if not is_final and normalized == self.runtime[meeting.id].latest_text:
            return None

        segment = TranscriptSegment(
            meeting_id=meeting.id,
            speaker_label=speaker_label,
            text=normalized,
            is_final=is_final,
            confidence=0.85 if is_final else 0.6,
            start_time_ms=0,
            end_time_ms=0,
        )
        session.add(segment)
        session.commit()
        session.refresh(segment)
        self.runtime[meeting.id].latest_text = normalized
        return segment

    async def handle_audio_chunk(self, session: Session, meeting: Meeting, audio_bytes: bytes) -> TranscriptSegment | None:
        if self.stt_provider.supports_streaming():
            streaming_session = await self._ensure_streaming_session(meeting)
            if streaming_session is not None:
                await streaming_session.append_audio(audio_bytes)
                return None

        transcript_text = await asyncio.to_thread(self.stt_provider.transcribe, audio_bytes)
        if not transcript_text:
            return None
        segment = self.handle_transcript(session, meeting, transcript_text, is_final=True, speaker_label="unknown")
        if segment:
            await self.broadcast(
                meeting.id,
                {
                    "type": "transcript:final",
                    "segment": segment.model_dump(),
                },
            )
            assistant_event = await self.maybe_generate_assistant(session, meeting, "audio_chunk")
            await self.broadcast(
                meeting.id,
                {
                    "type": f"assistant:{assistant_event.event_type}",
                    "event": assistant_event.model_dump(),
                },
            )
        return segment

    async def maybe_generate_assistant(self, session: Session, meeting: Meeting, trigger_type: str) -> AssistantEvent:
        segments = self._meeting_segments(session, meeting.id)
        events = self._meeting_events(session, meeting.id)
        base_context = ContextBuilder.build(meeting.instruction_prompt, meeting.assistant_mode, segments, events)
        context = AssistantContext(
            instruction=base_context.instruction,
            assistant_mode=base_context.assistant_mode,
            recent_transcript=base_context.recent_transcript,
            memory_summary=base_context.memory_summary,
            extracted_signals=base_context.extracted_signals,
            trigger_type=trigger_type,
        )
        result = await asyncio.to_thread(self.assistant_engine.generate, context)
        assistant_event = AssistantEvent(
            meeting_id=meeting.id,
            event_type=result.event_type,
            trigger_type=result.trigger_type,
            input_context_json=context.model_dump(),
            output_text=result.output_text,
        )
        session.add(assistant_event)
        session.commit()
        session.refresh(assistant_event)
        self.runtime[meeting.id].last_assistant_at = utc_now()
        return assistant_event

    def generate_summary(self, session: Session, meeting: Meeting) -> MeetingSummary:
        segments = self._meeting_segments(session, meeting.id)
        events = self._meeting_events(session, meeting.id)
        package = self.summary_generator.generate(segments, events)
        summary = MeetingSummary(
            meeting_id=meeting.id,
            summary_text=package.summary_text,
            action_items_json=package.action_items_json,
            decisions_json=package.decisions_json,
            blockers_json=package.blockers_json,
            followup_email_text=package.followup_email_text,
        )
        session.add(summary)
        session.commit()
        session.refresh(summary)
        return summary

    async def close_meeting(self, meeting_id: int) -> None:
        streaming_session = self.streaming_sessions.pop(meeting_id, None)
        if streaming_session is not None:
            await streaming_session.close()
        self.runtime.pop(meeting_id, None)


runtime_manager = SessionRuntimeManager()
