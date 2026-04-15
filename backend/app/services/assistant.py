from __future__ import annotations

from dataclasses import dataclass

from app.schemas.assistant import AssistantContext
from app.services.llm import get_llm_provider


@dataclass
class AssistantResult:
    event_type: str
    trigger_type: str
    output_text: str
    payload_type: str = "suggestion"


class AssistantEngine:
    def __init__(self) -> None:
        self.provider = get_llm_provider()

    def generate(self, context: AssistantContext) -> AssistantResult:
        result = self.provider.generate(context)
        return AssistantResult(result.type, context.trigger_type, result.text, result.type)
