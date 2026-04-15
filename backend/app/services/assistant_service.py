class MockAssistantService:
    def generate(self, instruction: str, context: dict, trigger: str, user_prompt: str | None = None) -> dict:
        transcript = context.get("recent_transcript", [])
        recent = transcript[-3:]
        bullets = " ".join(f"{item['speaker']}: {item['text']}" for item in recent)
        if trigger == "user_prompt" and user_prompt:
            text = f"Requested response based on instruction '{instruction}': {user_prompt}. Context: {bullets}"
            return {"type": "suggestion", "text": text}
        text = f"Trigger '{trigger}' under instruction '{instruction}'. Suggested note: {bullets}".strip()
        return {"type": "alert" if trigger == "keyword_hit" else "suggestion", "text": text}

    def summarize(self, transcript_text: str) -> dict:
        sentences = [segment.strip() for segment in transcript_text.split(".") if segment.strip()]
        summary = ". ".join(sentences[:3]) if sentences else "No transcript captured."
        action_items = [
            f"Review: {sentence[:100]}" for sentence in sentences if any(k in sentence.lower() for k in ["next", "action", "follow up", "deadline"])
        ][:5]
        return {"summary": summary, "action_items": action_items}
