# Server - API Routes

**Purpose:** Detailed documentation of REST API endpoints

---

## Base URL

```
Production: https://api.prem.app
Local Dev:  http://localhost:8787
```

## Authentication

All endpoints (except health) require Bearer token authentication:

```http
Authorization: Bearer {access_token}
```

## Common Response Format

### Success

```json
{
  "data": { ... },
  "meta": {
    "timestamp": "2026-02-07T12:00:00Z"
  }
}
```

### Error

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable message",
    "details": { ... }
  }
}
```

## Health Endpoints

### GET /health

Liveness check - returns 200 if server is running.

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2026-02-07T12:00:00Z"
}
```

### GET /ready

Readiness check - returns 200 if all dependencies are reachable.

**Response:**
```json
{
  "status": "ready",
  "dependencies": {
    "chronograph": "healthy",
    "storage": "healthy"
  }
}
```

## Agent Endpoints

### POST /agent/chat

Non-streaming chat with agent.

**Request:**
```json
{
  "threadId": "thread-123",
  "message": "Hello, can you help me?"
}
```

**Response:**
```json
{
  "data": {
    "id": "msg-456",
    "role": "assistant",
    "content": "I'd be happy to help! What do you need?",
    "createdAt": "2026-02-07T12:00:00Z"
  }
}
```

### POST /agent/stream

Streaming chat with agent (Server-Sent Events).

**Request:**
```json
{
  "threadId": "thread-123",
  "message": "Hello, can you help me?"
}
```

**Response:** SSE stream

```
event: message
data: {"type": "text", "content": "I'd"}

event: message
data: {"type": "text", "content": " be"}

event: message
data: {"type": "text", "content": " happy"}

event: done
data: {}
```

## Thread Endpoints

### GET /threads

List all threads for the authenticated user.

**Query Parameters:**
- `limit` (optional): Number of threads to return (default: 20)
- `offset` (optional): Pagination offset (default: 0)

**Response:**
```json
{
  "data": [
    {
      "id": "thread-123",
      "title": "Project Planning",
      "createdAt": "2026-02-07T10:00:00Z",
      "updatedAt": "2026-02-07T12:00:00Z",
      "messageCount": 15
    }
  ],
  "meta": {
    "total": 42,
    "limit": 20,
    "offset": 0
  }
}
```

### POST /threads

Create a new thread.

**Request:**
```json
{
  "title": "New Project Discussion"
}
```

**Response:**
```json
{
  "data": {
    "id": "thread-456",
    "title": "New Project Discussion",
    "createdAt": "2026-02-07T12:00:00Z",
    "updatedAt": "2026-02-07T12:00:00Z",
    "messageCount": 0
  }
}
```

### GET /threads/:id

Get a specific thread.

**Response:**
```json
{
  "data": {
    "id": "thread-123",
    "title": "Project Planning",
    "createdAt": "2026-02-07T10:00:00Z",
    "updatedAt": "2026-02-07T12:00:00Z",
    "messageCount": 15
  }
}
```

### DELETE /threads/:id

Delete a thread and all its messages.

**Response:** 204 No Content

### GET /threads/:id/messages

Get messages in a thread.

**Query Parameters:**
- `limit` (optional): Number of messages (default: 50)
- `before` (optional): Get messages before this ID (pagination)

**Response:**
```json
{
  "data": [
    {
      "id": "msg-789",
      "role": "user",
      "content": "Hello!",
      "createdAt": "2026-02-07T12:00:00Z"
    },
    {
      "id": "msg-790",
      "role": "assistant",
      "content": "Hi there!",
      "createdAt": "2026-02-07T12:00:01Z"
    }
  ]
}
```

### POST /threads/:id/messages

Add a message to a thread.

**Request:**
```json
{
  "content": "Can you help with this?"
}
```

**Response:**
```json
{
  "data": {
    "id": "msg-791",
    "role": "user",
    "content": "Can you help with this?",
    "createdAt": "2026-02-07T12:05:00Z"
  }
}
```

## Task Endpoints

### GET /tasks

List all tasks for the user.

**Query Parameters:**
- `status` (optional): Filter by status (pending, in_progress, completed)
- `limit` (optional): Number of tasks (default: 20)

**Response:**
```json
{
  "data": [
    {
      "id": "task-123",
      "title": "Review document",
      "description": "Review the Q4 report",
      "status": "pending",
      "dueDate": "2026-02-10T00:00:00Z",
      "createdAt": "2026-02-07T12:00:00Z"
    }
  ]
}
```

### POST /tasks

Create a new task.

**Request:**
```json
{
  "title": "New Task",
  "description": "Task description",
  "dueDate": "2026-02-10T00:00:00Z"
}
```

**Response:**
```json
{
  "data": {
    "id": "task-456",
    "title": "New Task",
    "description": "Task description",
    "status": "pending",
    "dueDate": "2026-02-10T00:00:00Z",
    "createdAt": "2026-02-07T12:00:00Z"
  }
}
```

### GET /tasks/:id

Get a specific task.

**Response:**
```json
{
  "data": {
    "id": "task-123",
    "title": "Review document",
    "description": "Review the Q4 report",
    "status": "pending",
    "dueDate": "2026-02-10T00:00:00Z",
    "createdAt": "2026-02-07T12:00:00Z"
  }
}
```

### PUT /tasks/:id

Update a task.

**Request:**
```json
{
  "title": "Updated title",
  "status": "in_progress"
}
```

**Response:**
```json
{
  "data": {
    "id": "task-123",
    "title": "Updated title",
    "status": "in_progress",
    "updatedAt": "2026-02-07T12:30:00Z"
  }
}
```

### DELETE /tasks/:id

Delete a task.

**Response:** 204 No Content

## File Endpoints

### GET /files

List files in the user's workspace.

**Query Parameters:**
- `path` (optional): Directory path (default: "/")

**Response:**
```json
{
  "data": [
    {
      "name": "documents",
      "type": "directory",
      "path": "/documents",
      "size": 0,
      "modifiedAt": "2026-02-07T10:00:00Z"
    },
    {
      "name": "report.pdf",
      "type": "file",
      "path": "/report.pdf",
      "size": 1024567,
      "modifiedAt": "2026-02-07T11:00:00Z"
    }
  ]
}
```

### POST /files/upload

Upload a file.

**Request:** Multipart form data
```
Content-Type: multipart/form-data

path: /uploads/document.pdf
file: (binary data)
```

**Response:**
```json
{
  "data": {
    "name": "document.pdf",
    "type": "file",
    "path": "/uploads/document.pdf",
    "size": 1024567,
    "uploadedAt": "2026-02-07T12:00:00Z"
  }
}
```

### GET /files/:path

Download a file.

**Response:** File binary data with appropriate Content-Type

### DELETE /files/:path

Delete a file or directory.

**Response:** 204 No Content

### POST /files/:path/exec

Execute a file (sandboxed).

**Request:**
```json
{
  "args": ["arg1", "arg2"]
}
```

**Response:**
```json
{
  "data": {
    "stdout": "Command output",
    "stderr": "",
    "exitCode": 0,
    "executionTime": 1250
  }
}
```

## Settings Endpoints

### GET /settings

Get user settings.

**Response:**
```json
{
  "data": {
    "theme": "dark",
    "notifications": true,
    "language": "en",
    "timezone": "America/New_York"
  }
}
```

### PUT /settings

Update user settings.

**Request:**
```json
{
  "theme": "light",
  "notifications": false
}
```

**Response:**
```json
{
  "data": {
    "theme": "light",
    "notifications": false,
    "language": "en",
    "timezone": "America/New_York"
  }
}
```

## Authentication Endpoints

### POST /auth/exchange

Exchange OAuth authorization code for tokens.

**Request:**
```json
{
  "code": "auth-code-from-oauth-provider",
  "codeVerifier": "pkce-code-verifier",
  "redirectUri": "http://localhost:9876/callback"
}
```

**Response:**
```json
{
  "data": {
    "accessToken": "eyJhbGciOiJIUzI1NiIs...",
    "refreshToken": "dGhpcyBpcyBhIHJlZnJlc2g...",
    "expiresAt": 1707312000
  }
}
```

## Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `UNAUTHORIZED` | 401 | Missing or invalid authentication |
| `FORBIDDEN` | 403 | Insufficient permissions |
| `NOT_FOUND` | 404 | Resource not found |
| `VALIDATION_ERROR` | 400 | Invalid request data |
| `RATE_LIMITED` | 429 | Too many requests |
| `INTERNAL_ERROR` | 500 | Server error |
| `SANDBOX_ERROR` | 500 | Sandbox execution failed |
| `STORAGE_ERROR` | 500 | File storage error |

## Rate Limiting

API endpoints are rate limited per user:

- **General endpoints:** 100 requests per minute
- **Agent endpoints:** 10 requests per minute
- **File upload:** 10 uploads per minute

Rate limit headers:
```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1707312000
```

---

*See [Server Overview](./README.md) for server architecture*  
*See [SDK Integration](../desktop/sdk-integration.md) for client usage*
