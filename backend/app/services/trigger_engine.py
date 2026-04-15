class TriggerEngine:
    KEYWORDS = {"deadline", "budget", "blocker", "risk", "next step", "price", "expensive"}

    def check(self, latest_text: str, user_prompt: str | None = None) -> dict:
        lowered = latest_text.lower()
        if user_prompt:
            return {"should_run": True, "name": "user_prompt"}
        if any(keyword in lowered for keyword in self.KEYWORDS):
            return {"should_run": True, "name": "keyword_hit"}
        return {"should_run": False, "name": "noop"}
