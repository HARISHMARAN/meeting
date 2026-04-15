from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TranscriptResult:
    text: str
    is_final: bool
    speaker_label: str = "unknown"
    confidence: float = 0.75


class TranscriptProcessor:
    def normalize(self, text: str) -> str:
        return " ".join(text.strip().split())

    def dedupe(self, previous_text: str, candidate_text: str) -> str:
        if candidate_text == previous_text:
            return ""
        return candidate_text

