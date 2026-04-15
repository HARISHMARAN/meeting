from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError

from app.core.config import get_settings
from app.schemas.assistant import AssistantContext, AssistantOutput


SYSTEM_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "system_prompt.md"


def load_system_prompt() -> str:
    return SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")


class LLMProvider:
    def generate(self, context: AssistantContext) -> AssistantOutput:
        raise NotImplementedError


class MockLLMProvider(LLMProvider):
    def generate(self, context: AssistantContext) -> AssistantOutput:
        combined_text = " ".join(item.get("text", "") for item in context.recent_transcript).lower()
        instruction = context.instruction.lower()

        if "summary" in instruction or "summarize" in instruction:
            return AssistantOutput(
                type="summary",
                text="Summary cue: the meeting is progressing and key points should be consolidated.",
            )

        if "flag" in instruction or "alert" in instruction:
            if any(keyword in combined_text for keyword in ("budget", "deadline", "blocker", "risk", "objection")):
                return AssistantOutput(
                    type="alert",
                    text="Alert: a risk or objection was detected in the latest transcript window.",
                )

        if "reply" in instruction or "draft" in instruction:
            return AssistantOutput(
                type="suggestion",
                text="Draft reply: Thanks, that makes sense. We can follow up with a concise next step.",
            )

        if context.assistant_mode == "on_demand":
            return AssistantOutput(type="suggestion", text="Waiting for an explicit user prompt.")

        return AssistantOutput(
            type="suggestion",
            text="Suggestion: keep the response grounded in the live transcript and user instruction.",
        )


class OpenAILLMProvider(LLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.system_prompt = load_system_prompt()

    def generate(self, context: AssistantContext) -> AssistantOutput:
        try:
            prompt = {
                "instruction": context.instruction,
                "assistant_mode": context.assistant_mode,
                "recent_transcript": context.recent_transcript,
                "memory_summary": context.memory_summary,
                "extracted_signals": context.extracted_signals,
                "trigger_type": context.trigger_type,
            }
            response = self.client.responses.parse(
                model=self.model,
                instructions=self.system_prompt,
                input=json.dumps(prompt, ensure_ascii=False),
                text_format=AssistantOutput,
            )
            parsed = getattr(response, "output_parsed", None)
            if parsed is None:
                text = getattr(response, "output_text", "") or ""
                try:
                    parsed = AssistantOutput.model_validate_json(text)
                except ValidationError:
                    parsed = AssistantOutput(type="suggestion", text=text or "No assistant output returned.")
            return parsed
        except Exception:
            return MockLLMProvider().generate(context)


@lru_cache
def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    if settings.llm_provider == "openai" and settings.openai_api_key:
        return OpenAILLMProvider(settings.openai_api_key, settings.llm_model)
    return MockLLMProvider()
