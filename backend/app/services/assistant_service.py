from __future__ import annotations

from app.schemas.assistant import AssistantContext
from app.services.llm import get_llm_provider
from app.services.summary import SummaryGenerator


class MockAssistantService:
    def generate(
        self,
        instruction: str,
        context: dict,
        trigger: str,
        user_prompt: str | None = None,
    ) -> dict:
        recent_transcript = context.get("recent_transcript", [])
        assistant_context = AssistantContext(
            instruction=f"{instruction}\n\nUser prompt: {user_prompt}" if user_prompt else instruction,
            assistant_mode=context.get("assistant_mode", "proactive"),
            recent_transcript=recent_transcript,
            memory_summary=context.get("memory_summary", ""),
            extracted_signals=context.get("extracted_signals", {}),
            trigger_type=trigger,
        )
        result = get_llm_provider().generate(assistant_context)
        return {"type": result.type, "text": result.text}

    def summarize(self, transcript_text: str) -> dict:
        package = SummaryGenerator().generate([], [])
        if transcript_text.strip():
            sentences = [segment.strip() for segment in transcript_text.split(".") if segment.strip()]
            package.summary_text = ". ".join(sentences[:3]) if sentences else package.summary_text
        return {
            "summary": package.summary_text,
            "action_items": [item["task"] for item in package.action_items_json],
        }

