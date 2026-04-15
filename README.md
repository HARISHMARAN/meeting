# Live Meeting Copilot

Local-first meeting copilot scaffold built for:

- browser microphone capture
- live transcript display
- instruction-driven assistant responses
- session persistence
- post-meeting summary and action items

## Stack

- Frontend: Next.js + React + TypeScript
- Backend: FastAPI + WebSocket
- Storage: PostgreSQL + Redis
- Deployment: Docker Compose

## What is implemented

- Meeting session creation
- Live WebSocket session loop
- Transcript segment persistence
- Assistant event persistence
- Meeting summary generation
- Frontend control panel, transcript panel, and assistant panel
- Browser speech-recognition fallback when available
- Mic chunk streaming to the backend

## What is still pluggable

- Production STT provider
- Production LLM provider
- Speaker diarization
- Calendar and meeting-platform integrations

## Run locally

```bash
docker compose up --build
```

Frontend:

- http://localhost:3000

Backend:

- http://localhost:8000/docs

## Real providers

Set these in `.env` to use OpenAI-backed transcription and response generation:

- `STT_PROVIDER=openai`
- `LLM_PROVIDER=openai`
- `OPENAI_API_KEY=...`
- `STT_MODEL=gpt-4o-mini-transcribe`
- `LLM_MODEL=gpt-4o-mini`

## Database migrations

The backend runs Alembic migrations on startup by default.

To run them manually:

```bash
cd backend
alembic upgrade head
```

## Tests

```bash
pytest -q backend/tests
```

## Environment

Copy `.env.example` to `.env` and adjust as needed.
# Meeting
