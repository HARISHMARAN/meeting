from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from app.models import AssistantEvent, TranscriptSegment


@dataclass
class MeetingContext:
    recent_transcript: list[dict]
    memory_summary: str
    extracted_signals: dict
    instruction: str
    assistant_mode: str


@dataclass
class RollingMemory:
    transcript: deque = field(default_factory=lambda: deque(maxlen=24))
    events: deque = field(default_factory=lambda: deque(maxlen=16))
    summary: str = ""

    def add_segment(self, segment: TranscriptSegment) -> None:
        self.transcript.append(segment)

    def add_event(self, event: AssistantEvent) -> None:
        self.events.append(event)


class ContextBuilder:
    @staticmethod
    def build(meeting_instruction: str, assistant_mode: str, segments: list[TranscriptSegment], events: list[AssistantEvent]) -> MeetingContext:
        recent_transcript = [
            {"speaker": segment.speaker_label, "text": segment.text}
            for segment in segments[-12:]
        ]
        extracted_signals = {
            "latest_events": [event.event_type for event in events[-8:]],
            "segment_count": len(segments),
        }
        memory_summary = " ".join(
            segment.text for segment in segments[-8:]
        )[:800]
        return MeetingContext(
            recent_transcript=recent_transcript,
            memory_summary=memory_summary,
            extracted_signals=extracted_signals,
            instruction=meeting_instruction,
            assistant_mode=assistant_mode,
        )

