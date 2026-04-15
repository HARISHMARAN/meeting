import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()


@router.websocket("/ws/meetings/{meeting_id}")
async def meeting_socket(websocket: WebSocket, meeting_id: int):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            event = message.get("event")
            payload = message.get("payload", {})

            if event == "ping":
                await websocket.send_json({"event": "pong", "payload": {"meeting_id": meeting_id}})
            elif event == "transcript:partial":
                await websocket.send_json({"event": "transcript:partial", "payload": payload})
            elif event == "assistant:prompt":
                await websocket.send_json({
                    "event": "assistant:suggestion",
                    "payload": {"text": f"Manual prompt received: {payload.get('prompt', '')}"},
                })
            else:
                await websocket.send_json({"event": "session:error", "payload": {"message": f"Unknown event: {event}"}})
    except WebSocketDisconnect:
        return
