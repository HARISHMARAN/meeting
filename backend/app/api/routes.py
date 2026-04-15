from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import Base, engine, get_db
from app.models.meeting import AssistantEvent, Meeting, TranscriptSegment
from app.schemas.meeting import AssistantPrompt, EndMeetingResponse, MeetingCreate, MeetingRead, TranscriptCreate
from app.services.assistant_service import MockAssistantService
from app.services.context_builder import ContextBuilder
from app.services.trigger_engine import TriggerEngine

router = APIRouter()
context_builder = ContextBuilder()
trigger_engine = TriggerEngine()
assistant_service = MockAssistantService()


@router.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)


@router.post("/meetings", response_model=MeetingRead)
def create_meeting(payload: MeetingCreate, db: Session = Depends(get_db)):
    meeting = Meeting(
        title=payload.title,
        participants_json=payload.participants,
        instruction_prompt=payload.instruction_prompt,
        assistant_mode=payload.assistant_mode,
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return meeting


@router.get("/meetings/{meeting_id}", response_model=MeetingRead)
def get_meeting(meeting_id: int, db: Session = Depends(get_db)):
    meeting = db.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return meeting


@router.get("/meetings/{meeting_id}/transcript")
def get_transcript(meeting_id: int, db: Session = Depends(get_db)):
    segments = db.execute(
        select(TranscriptSegment).where(TranscriptSegment.meeting_id == meeting_id).order_by(TranscriptSegment.id.asc())
    ).scalars().all()
    return segments


@router.post("/meetings/{meeting_id}/transcript")
def add_transcript_segment(meeting_id: int, payload: TranscriptCreate, db: Session = Depends(get_db)):
    meeting = db.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    segment = TranscriptSegment(meeting_id=meeting_id, **payload.model_dump())
    db.add(segment)
    db.commit()
    db.refresh(segment)

    trigger = trigger_engine.check(payload.text)
    assistant_output = None
    if trigger["should_run"] and meeting.assistant_mode != "passive":
        context = context_builder.build(db, meeting_id)
        assistant_output = assistant_service.generate(meeting.instruction_prompt, context, trigger["name"])
        event = AssistantEvent(
            meeting_id=meeting_id,
            event_type=assistant_output["type"],
            trigger_type=trigger["name"],
            input_context_json=context,
            output_text=assistant_output["text"],
        )
        db.add(event)
        db.commit()

    return {"segment": segment, "assistant": assistant_output}


@router.post("/meetings/{meeting_id}/ask")
def ask_assistant(meeting_id: int, payload: AssistantPrompt, db: Session = Depends(get_db)):
    meeting = db.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    context = context_builder.build(db, meeting_id)
    assistant_output = assistant_service.generate(meeting.instruction_prompt, context, "user_prompt", payload.prompt)
    event = AssistantEvent(
        meeting_id=meeting_id,
        event_type=assistant_output["type"],
        trigger_type="user_prompt",
        input_context_json=context,
        output_text=assistant_output["text"],
    )
    db.add(event)
    db.commit()
    return assistant_output


@router.post("/meetings/{meeting_id}/end", response_model=EndMeetingResponse)
def end_meeting(meeting_id: int, db: Session = Depends(get_db)):
    meeting = db.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    segments = db.execute(
        select(TranscriptSegment).where(TranscriptSegment.meeting_id == meeting_id).order_by(TranscriptSegment.id.asc())
    ).scalars().all()
    transcript_text = ". ".join(segment.text for segment in segments)
    summary = assistant_service.summarize(transcript_text)
    meeting.status = "ended"
    meeting.ended_at = datetime.utcnow()
    db.commit()
    return summary
