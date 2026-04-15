from __future__ import annotations

from pydantic import BaseModel, Field


class AssistantContext(BaseModel):
    instruction: str
    assistant_mode: str
    recent_transcript: list[dict] = Field(default_factory=list)
    memory_summary: str = ""
    extracted_signals: dict = Field(default_factory=dict)
    trigger_type: str


class AssistantOutput(BaseModel):
    type: str
    text: str

