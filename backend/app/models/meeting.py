from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Column, Field, SQLModel
from sqlalchemy import JSON


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    email: str
    created_at: datetime = Field(default_factory=utc_now, index=True)


class Meeting(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, index=True, foreign_key="user.id")
    title: str
    participants_json: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    instruction_prompt: str
    assistant_mode: str = "proactive"
    started_at: datetime = Field(default_factory=utc_now, index=True)
    ended_at: Optional[datetime] = None
    status: str = "active"
    created_at: datetime = Field(default_factory=utc_now, index=True)


class TranscriptSegment(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    meeting_id: int = Field(index=True, foreign_key="meeting.id")
    speaker_label: str = "unknown"
    text: str
    start_time_ms: int = 0
    end_time_ms: int = 0
    is_final: bool = True
    confidence: float = 1.0
    created_at: datetime = Field(default_factory=utc_now, index=True)


class AssistantEvent(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    meeting_id: int = Field(index=True, foreign_key="meeting.id")
    event_type: str
    trigger_type: str
    input_context_json: dict = Field(default_factory=dict, sa_column=Column(JSON))
    output_text: str
    created_at: datetime = Field(default_factory=utc_now, index=True)


class MeetingSummary(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    meeting_id: int = Field(index=True, foreign_key="meeting.id")
    summary_text: str
    action_items_json: list[dict] = Field(default_factory=list, sa_column=Column(JSON))
    decisions_json: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    blockers_json: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    followup_email_text: str = ""
    created_at: datetime = Field(default_factory=utc_now, index=True)
