from __future__ import annotations

import asyncio

from sqlmodel import Session

from app.core.database import get_engine
from app.models import Meeting
from app.workers.session_runtime import runtime_manager


def test_create_meeting_and_fetch_transcript(client):
    response = client.post(
        "/api/meetings",
        json={
            "title": "Client Discovery Call",
            "participants": ["Alice", "Bob"],
            "instruction_prompt": "Flag pricing objections and draft short replies.",
            "assistant_mode": "proactive",
        },
    )

    assert response.status_code == 200
    meeting = response.json()
    assert meeting["title"] == "Client Discovery Call"
    assert meeting["status"] == "active"

    transcript_response = client.get(f"/api/meetings/{meeting['id']}/transcript")
    assert transcript_response.status_code == 200
    assert transcript_response.json() == []


def test_runtime_audio_chunk_and_summary(client):
    response = client.post(
        "/api/meetings",
        json={
            "title": "Budget Review",
            "participants": ["Client", "Sales"],
            "instruction_prompt": "Flag pricing objections and draft short replies.",
            "assistant_mode": "proactive",
        },
    )
    meeting_payload = response.json()

    with Session(get_engine()) as session:
        meeting = session.get(Meeting, meeting_payload["id"])
        assert meeting is not None

        segment = asyncio.run(runtime_manager.handle_audio_chunk(session, meeting, b"\x00" * 2048))
        assert segment is not None
        assert segment.is_final is True
        assert segment.text

        assistant_event = asyncio.run(runtime_manager.maybe_generate_assistant(session, meeting, "audio_chunk"))
        assert assistant_event.event_type in {"suggestion", "alert", "summary"}
        assert assistant_event.output_text

        summary = runtime_manager.generate_summary(session, meeting)
        assert summary.summary_text
        assert isinstance(summary.action_items_json, list)

    end_response = client.post(f"/api/meetings/{meeting_payload['id']}/end")
    assert end_response.status_code == 200
    end_payload = end_response.json()
    assert end_payload["status"] == "ended"

    summary_response = client.get(f"/api/meetings/{meeting_payload['id']}/summary")
    assert summary_response.status_code == 200
    summary = summary_response.json()
    assert summary["summary_text"]
    assert isinstance(summary["action_items_json"], list)


def test_exports(client):
    response = client.post(
        "/api/meetings",
        json={
            "title": "Export Meeting",
            "participants": ["Client", "Sales"],
            "instruction_prompt": "Summarize action items.",
            "assistant_mode": "passive",
        },
    )
    meeting_payload = response.json()

    with Session(get_engine()) as session:
        meeting = session.get(Meeting, meeting_payload["id"])
        assert meeting is not None
        asyncio.run(runtime_manager.handle_audio_chunk(session, meeting, b"\x00" * 2048))
        runtime_manager.generate_summary(session, meeting)

    txt_response = client.get(f"/api/meetings/{meeting_payload['id']}/export/txt")
    assert txt_response.status_code == 200
    assert txt_response.headers["content-type"].startswith("text/plain")
    assert "attachment;" in txt_response.headers["content-disposition"]

    docx_response = client.get(f"/api/meetings/{meeting_payload['id']}/export/docx")
    assert docx_response.status_code == 200
    assert docx_response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    pdf_response = client.get(f"/api/meetings/{meeting_payload['id']}/export/pdf")
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"].startswith("application/pdf")
