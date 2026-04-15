from __future__ import annotations

import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlmodel import Session

from app.core.database import get_engine
from app.models import Meeting
from app.workers.session_runtime import runtime_manager

router = APIRouter()


@router.websocket("/ws/meetings/{meeting_id}")
async def meeting_socket(websocket: WebSocket, meeting_id: int) -> None:
    await websocket.accept()
    runtime_manager.register_socket(meeting_id, websocket)
    try:
        with Session(get_engine()) as session:
            meeting = session.get(Meeting, meeting_id)
            if not meeting:
                await websocket.send_json({"type": "session:error", "message": "Meeting not found"})
                await websocket.close()
                return

            await websocket.send_json(
                {
                    "type": "session:ready",
                    "meeting_id": meeting.id,
                    "title": meeting.title,
                    "assistant_mode": meeting.assistant_mode,
                }
            )

            while True:
                message = await websocket.receive()
                if message.get("text"):
                    payload = json.loads(message["text"])
                    msg_type = payload.get("type")
                    legacy_event = payload.get("event")

                    if legacy_event == "ping":
                        await websocket.send_json({"event": "pong", "payload": {"meeting_id": meeting_id}})
                        continue

                    if msg_type == "instruction:update":
                        meeting.instruction_prompt = payload.get("instruction_prompt", meeting.instruction_prompt)
                        session.add(meeting)
                        session.commit()
                        await websocket.send_json({"type": "session:ack", "message": "Instruction updated"})
                        continue

                    if legacy_event == "instruction:update":
                        meeting.instruction_prompt = payload.get("payload", {}).get(
                            "instruction_prompt", meeting.instruction_prompt
                        )
                        session.add(meeting)
                        session.commit()
                        continue

                    if msg_type in {"transcript:partial", "transcript:final"}:
                        segment = runtime_manager.handle_transcript(
                            session,
                            meeting,
                            payload.get("text", ""),
                            is_final=msg_type == "transcript:final",
                            speaker_label=payload.get("speaker_label", "unknown"),
                        )
                        if segment:
                            await runtime_manager.broadcast(
                                meeting.id,
                                {
                                    "type": msg_type,
                                    "segment": segment.model_dump(),
                                },
                            )
                            if msg_type == "transcript:final":
                                assistant_event = await runtime_manager.maybe_generate_assistant(
                                    session, meeting, payload.get("trigger_type", "transcript_final")
                                )
                                await runtime_manager.broadcast(
                                    meeting.id,
                                    {
                                        "type": f"assistant:{assistant_event.event_type}",
                                        "event": assistant_event.model_dump(),
                                    },
                                )
                        continue

                    if legacy_event in {"transcript:partial", "transcript:final"}:
                        continue

                    if msg_type == "assistant:prompt":
                        assistant_event = await runtime_manager.maybe_generate_assistant(
                            session, meeting, "manual_prompt"
                        )
                        await websocket.send_json(
                            {
                                "type": f"assistant:{assistant_event.event_type}",
                                "event": assistant_event.model_dump(),
                            }
                        )
                        continue

                    if legacy_event == "assistant:prompt":
                        continue

                    if msg_type == "session:end":
                        await websocket.send_json({"type": "session:ack", "message": "Session ending"})
                        await runtime_manager.close_meeting(meeting.id)
                        break

                    if legacy_event == "session:end":
                        await runtime_manager.close_meeting(meeting.id)
                        break

                if message.get("bytes"):
                    runtime_manager.runtime[meeting_id].audio_chunks += 1
                    segment = await runtime_manager.handle_audio_chunk(session, meeting, message["bytes"])
                    await websocket.send_json(
                        {
                            "type": "session:ack",
                            "message": f"Audio chunk received ({runtime_manager.runtime[meeting_id].audio_chunks})",
                        }
                    )
                    if segment:
                        await runtime_manager.broadcast(
                            meeting.id,
                            {
                                "type": "transcript:final",
                                "segment": segment.model_dump(),
                            },
                        )
                        assistant_event = await runtime_manager.maybe_generate_assistant(session, meeting, "audio_chunk")
                        await runtime_manager.broadcast(
                            meeting.id,
                            {
                                "type": f"assistant:{assistant_event.event_type}",
                                "event": assistant_event.model_dump(),
                            },
                        )
    except WebSocketDisconnect:
        pass
    finally:
        await runtime_manager.close_meeting(meeting_id)
        runtime_manager.unregister_socket(meeting_id, websocket)

