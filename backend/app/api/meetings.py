from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from app.core.database import get_session
from app.models import AssistantEvent, Meeting, MeetingSummary, TranscriptSegment
from app.schemas.assistant import AssistantContext
from app.schemas.meeting import AssistantPrompt, EndMeetingResponse, MeetingCreate, TranscriptCreate
from app.services.context_builder import ContextBuilder
from app.services.export import export_service
from app.services.llm import get_llm_provider
from app.services.trigger_engine import TriggerEngine
from app.workers.session_runtime import runtime_manager

router = APIRouter(prefix="/api/meetings", tags=["meetings"])
context_builder = ContextBuilder()
trigger_engine = TriggerEngine()


@router.post("")
def create_meeting(payload: MeetingCreate, session: Session = Depends(get_session)) -> Meeting:
    meeting = Meeting(
        title=payload.title,
        participants_json=payload.participants,
        instruction_prompt=payload.instruction_prompt,
        assistant_mode=payload.assistant_mode,
        status="active",
    )
    session.add(meeting)
    session.commit()
    session.refresh(meeting)
    return meeting


@router.post("/{meeting_id}/transcript")
def add_transcript_segment(
    meeting_id: int,
    payload: TranscriptCreate,
    session: Session = Depends(get_session),
) -> dict:
    meeting = session.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    segment = TranscriptSegment(meeting_id=meeting_id, **payload.model_dump())
    session.add(segment)
    session.commit()
    session.refresh(segment)

    assistant_output: dict | None = None
    trigger = trigger_engine.check(payload.text)
    if trigger["should_run"] and meeting.assistant_mode != "passive":
        segments = list(
            session.exec(
                select(TranscriptSegment)
                .where(TranscriptSegment.meeting_id == meeting_id)
                .order_by(TranscriptSegment.created_at)
            ).all()
        )
        events = list(
            session.exec(
                select(AssistantEvent)
                .where(AssistantEvent.meeting_id == meeting_id)
                .order_by(AssistantEvent.created_at)
            ).all()
        )
        base_context = context_builder.build(meeting.instruction_prompt, meeting.assistant_mode, segments, events)
        assistant_context = AssistantContext(
            instruction=base_context.instruction,
            assistant_mode=base_context.assistant_mode,
            recent_transcript=base_context.recent_transcript,
            memory_summary=base_context.memory_summary,
            extracted_signals=base_context.extracted_signals,
            trigger_type=trigger["name"],
        )
        result = get_llm_provider().generate(assistant_context)
        assistant_event = AssistantEvent(
            meeting_id=meeting_id,
            event_type=result.type,
            trigger_type=trigger["name"],
            input_context_json=assistant_context.model_dump(),
            output_text=result.text,
        )
        session.add(assistant_event)
        session.commit()
        session.refresh(assistant_event)
        assistant_output = {"type": result.type, "text": result.text}

    return {"segment": segment, "assistant": assistant_output}


@router.get("/{meeting_id}")
def get_meeting(meeting_id: int, session: Session = Depends(get_session)) -> Meeting:
    meeting = session.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return meeting


@router.get("/{meeting_id}/transcript")
def get_transcript(meeting_id: int, session: Session = Depends(get_session)) -> list[TranscriptSegment]:
    statement = select(TranscriptSegment).where(TranscriptSegment.meeting_id == meeting_id).order_by(TranscriptSegment.created_at)
    return list(session.exec(statement).all())


@router.post("/{meeting_id}/ask")
def ask_assistant(meeting_id: int, payload: AssistantPrompt, session: Session = Depends(get_session)) -> dict:
    meeting = session.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    segments = list(
        session.exec(
            select(TranscriptSegment).where(TranscriptSegment.meeting_id == meeting_id).order_by(TranscriptSegment.created_at)
        ).all()
    )
    events = list(
        session.exec(
            select(AssistantEvent).where(AssistantEvent.meeting_id == meeting_id).order_by(AssistantEvent.created_at)
        ).all()
    )
    base_context = context_builder.build(meeting.instruction_prompt, meeting.assistant_mode, segments, events)
    assistant_context = AssistantContext(
        instruction=f"{base_context.instruction}\n\nUser prompt: {payload.prompt}",
        assistant_mode=base_context.assistant_mode,
        recent_transcript=base_context.recent_transcript,
        memory_summary=base_context.memory_summary,
        extracted_signals=base_context.extracted_signals,
        trigger_type="user_prompt",
    )
    result = get_llm_provider().generate(assistant_context)
    assistant_event = AssistantEvent(
        meeting_id=meeting_id,
        event_type=result.type,
        trigger_type="user_prompt",
        input_context_json=assistant_context.model_dump(),
        output_text=result.text,
    )
    session.add(assistant_event)
    session.commit()
    session.refresh(assistant_event)
    return {"type": result.type, "text": result.text}


@router.get("/{meeting_id}/summary")
def get_summary(meeting_id: int, session: Session = Depends(get_session)) -> MeetingSummary:
    statement = select(MeetingSummary).where(MeetingSummary.meeting_id == meeting_id).order_by(MeetingSummary.created_at.desc())
    summary = session.exec(statement).first()
    if not summary:
        raise HTTPException(status_code=404, detail="Summary not found")
    return summary


@router.post("/{meeting_id}/end", response_model=EndMeetingResponse)
async def end_meeting(meeting_id: int, session: Session = Depends(get_session)) -> dict:
    meeting = session.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    meeting.status = "ended"
    meeting.ended_at = datetime.now(timezone.utc)
    session.add(meeting)
    session.commit()
    summary = runtime_manager.generate_summary(session, meeting)
    await runtime_manager.broadcast(
        meeting_id,
        {
            "type": "assistant:summary",
            "meeting_id": meeting_id,
            "summary": summary.summary_text,
        },
    )
    await runtime_manager.close_meeting(meeting_id)
    return {"status": "ended", "meeting_id": meeting_id, "summary_id": summary.id}


@router.get("/{meeting_id}/export/txt")
def export_meeting_txt(meeting_id: int) -> StreamingResponse:
    try:
        content, filename = export_service.export_txt(meeting_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return StreamingResponse(
        iter([content]),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{meeting_id}/export/docx")
def export_meeting_docx(meeting_id: int) -> StreamingResponse:
    try:
        content, filename = export_service.export_docx(meeting_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return StreamingResponse(
        iter([content]),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{meeting_id}/export/pdf")
def export_meeting_pdf(meeting_id: int) -> StreamingResponse:
    try:
        content, filename = export_service.export_pdf(meeting_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return StreamingResponse(
        iter([content]),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
