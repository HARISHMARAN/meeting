from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from sqlmodel import Session, select

from app.core.database import get_engine
from app.models import Meeting, MeetingSummary, TranscriptSegment
from app.services.summary import SummaryGenerator


@dataclass
class ExportPayload:
    filename_base: str
    text_content: str
    title: str


class ExportService:
    def _load_current_payload(self, session: Session, meeting_id: int) -> ExportPayload:
        meeting = session.get(Meeting, meeting_id)
        if not meeting:
            raise ValueError("Meeting not found")

        transcript_stmt = select(TranscriptSegment).where(TranscriptSegment.meeting_id == meeting_id).order_by(TranscriptSegment.created_at)
        segments = list(session.exec(transcript_stmt).all())
        summary_stmt = select(MeetingSummary).where(MeetingSummary.meeting_id == meeting_id).order_by(MeetingSummary.created_at.desc())
        summary = session.exec(summary_stmt).first()
        if summary is None:
            summary = None
            package = SummaryGenerator().generate(segments, [])
        else:
            package = None

        transcript_lines = [f"[{segment.speaker_label}] {segment.text}" for segment in segments]
        summary_text = summary.summary_text if summary else package.summary_text
        action_items = summary.action_items_json if summary else package.action_items_json
        decisions = summary.decisions_json if summary else package.decisions_json
        blockers = summary.blockers_json if summary else package.blockers_json
        followup = summary.followup_email_text if summary else package.followup_email_text

        action_lines = [f"- {item}" for item in action_items] if action_items else ["- None"]
        decision_lines = [f"- {item}" for item in decisions] if decisions else ["- None"]
        blocker_lines = [f"- {item}" for item in blockers] if blockers else ["- None"]

        text_content = "\n".join(
            [
                f"Meeting: {meeting.title}",
                f"Participants: {', '.join(meeting.participants_json)}",
                f"Assistant mode: {meeting.assistant_mode}",
                "",
                "Transcript:",
                *transcript_lines,
                "",
                "Summary:",
                summary_text,
                "",
                "Action items:",
                *action_lines,
                "",
                "Decisions:",
                *decision_lines,
                "",
                "Blockers:",
                *blocker_lines,
                "",
                "Follow-up email:",
                followup,
            ]
        )
        return ExportPayload(filename_base=meeting.title.replace(" ", "_").lower(), text_content=text_content, title=meeting.title)

    def export_txt(self, meeting_id: int) -> tuple[bytes, str]:
        with Session(get_engine()) as session:
            payload = self._load_current_payload(session, meeting_id)
        return payload.text_content.encode("utf-8"), f"{payload.filename_base}.txt"

    def export_docx(self, meeting_id: int) -> tuple[bytes, str]:
        with Session(get_engine()) as session:
            payload = self._load_current_payload(session, meeting_id)

        document = Document()
        document.add_heading(payload.title, level=1)
        for line in payload.text_content.splitlines():
            document.add_paragraph(line)
        buffer = BytesIO()
        document.save(buffer)
        return buffer.getvalue(), f"{payload.filename_base}.docx"

    def export_pdf(self, meeting_id: int) -> tuple[bytes, str]:
        with Session(get_engine()) as session:
            payload = self._load_current_payload(session, meeting_id)

        buffer = BytesIO()
        document = SimpleDocTemplate(buffer, pagesize=letter)
        styles = getSampleStyleSheet()
        story = []
        for line in payload.text_content.splitlines():
            if not line.strip():
                story.append(Spacer(1, 10))
            else:
                story.append(Paragraph(line.replace("\n", "<br/>"), styles["BodyText"]))
        document.build(story)
        return buffer.getvalue(), f"{payload.filename_base}.pdf"


export_service = ExportService()
