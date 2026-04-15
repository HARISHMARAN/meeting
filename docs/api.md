# API

## REST

### `POST /api/meetings`

Create a meeting session.

### `GET /api/meetings/{meeting_id}`

Fetch meeting metadata.

### `GET /api/meetings/{meeting_id}/transcript`

Fetch transcript history.

### `GET /api/meetings/{meeting_id}/summary`

Fetch the current summary payload.

### `POST /api/meetings/{meeting_id}/end`

Close the meeting and generate final summary artifacts.

## WebSocket

### Client -> Server

- `session:start`
- `audio:chunk`
- `instruction:update`
- `assistant:prompt`
- `transcript:partial`
- `transcript:final`
- `session:end`

### Server -> Client

- `transcript:partial`
- `transcript:final`
- `assistant:suggestion`
- `assistant:alert`
- `assistant:summary`
- `session:error`

