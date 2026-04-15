# Architecture

## Request flow

1. The browser creates a meeting session.
2. The browser opens a WebSocket to the backend.
3. The browser streams microphone chunks and live transcript text.
4. The backend stores transcript segments and assistant outputs.
5. The trigger engine decides when to generate an assistant response.
6. The summary worker composes the final meeting summary on close.

## Runtime design

- Browser speech recognition is used as a development fallback for live transcript text.
- MediaRecorder audio chunks are still streamed to the backend for future STT integration.
- Backend providers are isolated behind interfaces so Whisper, OpenAI, or another provider can be swapped in without rewriting the app flow.

## Persistence

- PostgreSQL stores meeting metadata, transcript segments, assistant events, and summaries.
- Redis is reserved for low-latency session state and future queues.

