from __future__ import annotations

from dataclasses import dataclass

from app.models import AssistantEvent, TranscriptSegment


@dataclass
class SummaryPackage:
    summary_text: str
    action_items_json: list[dict]
    decisions_json: list[str]
    blockers_json: list[str]
    followup_email_text: str


class SummaryGenerator:
    def generate(self, segments: list[TranscriptSegment], events: list[AssistantEvent]) -> SummaryPackage:
        key_text = " ".join(segment.text for segment in segments[-20:]).strip()
        summary_text = key_text[:500] if key_text else "No transcript was captured for this meeting."

        action_items_json = [
            {"owner": "Unassigned", "task": "Review transcript and assign next steps."},
        ]
        decisions_json = [event.output_text for event in events if event.event_type == "summary"][:5]
        blockers_json = [
            segment.text
            for segment in segments
            if any(keyword in segment.text.lower() for keyword in ("blocker", "budget", "deadline", "risk"))
        ][:5]
        followup_email_text = (
            "Thanks for the meeting. Here is a short recap of the discussion, open action items, and next steps."
        )
        return SummaryPackage(
            summary_text=summary_text,
            action_items_json=action_items_json,
            decisions_json=decisions_json,
            blockers_json=blockers_json,
            followup_email_text=followup_email_text,
        )

