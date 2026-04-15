from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class MeetingCreate(BaseModel):
    title: str
    participants: list[str] = Field(default_factory=list)
    instruction_prompt: str
    assistant_mode: str = "proactive"
    created_by: Optional[str] = None


class MeetingRead(BaseModel):
    id: int
    title: str
    participants: list[str]
    instruction_prompt: str
    assistant_mode: str
    started_at: datetime
    ended_at: Optional[datetime]
    status: str


class TranscriptSegmentRead(BaseModel):
    id: int
    meeting_id: int
    speaker_label: str
    text: str
    start_time_ms: int
    end_time_ms: int
    is_final: bool
    confidence: float
    created_at: datetime


class MeetingSummaryRead(BaseModel):
    id: int
    meeting_id: int
    summary_text: str
    action_items_json: list[dict]
    decisions_json: list[str]
    blockers_json: list[str]
    followup_email_text: str
    created_at: datetime


class TranscriptCreate(BaseModel):
    speaker_label: str = "unknown"
    text: str
    start_time_ms: int = 0
    end_time_ms: int = 0
    is_final: bool = True
    confidence: float = 1.0


class AssistantPrompt(BaseModel):
    prompt: str


class EndMeetingResponse(BaseModel):
    status: str
    meeting_id: int
    summary_id: int


class AssistantMessage(BaseModel):
    type: str
    text: str
    trigger_type: str
    context: dict


class SessionStartMessage(BaseModel):
    meeting_id: int
    title: str
    instruction_prompt: str
    assistant_mode: str
    participants: list[str] = Field(default_factory=list)
