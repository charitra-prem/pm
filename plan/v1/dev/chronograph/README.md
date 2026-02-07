# Chronograph Integration

**Repository:** premAI-io/chronograph  
**Location:** `apps/chronograph/` (git submodule)  
**Technology:** Python

---

## Overview

Chronograph is a Python-based background job processing service. It handles long-running tasks, scheduled jobs, and asynchronous operations that shouldn't block the main agent server.

**Integration Type:** Git submodule (not part of pnpm workspace)

## Purpose

- Background job processing
- Task scheduling
- Long-running operations
- Async task queue

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Agent Server (Node.js)                                     │
│  └── Needs async task                                      │
│       │                                                     │
│       ▼                                                     │
│  HTTP POST /jobs                                            │
│       │                                                     │
└───────┼─────────────────────────────────────────────────────┘
        │
        ▼ HTTP API
┌─────────────────────────────────────────────────────────────┐
│  Chronograph (Python)                                       │
│  ├── Job queue                                              │
│  ├── Workers                                                │
│  └── SQLite for job state                                   │
└─────────────────────────────────────────────────────────────┘
```

## API Contract

### Submit Job

```http
POST /jobs
Content-Type: application/json

{
  "type": "string",
  "payload": object,
  "priority": "low" | "normal" | "high",
  "scheduled_at": "ISO8601 timestamp (optional)"
}

Response:
{
  "id": "job-id",
  "status": "queued",
  "created_at": "ISO8601 timestamp"
}
```

### Get Job Status

```http
GET /jobs/:id

Response:
{
  "id": "job-id",
  "type": "string",
  "status": "queued" | "running" | "completed" | "failed",
  "result": object (if completed),
  "error": string (if failed),
  "created_at": "ISO8601 timestamp",
  "started_at": "ISO8601 timestamp (optional)",
  "completed_at": "ISO8601 timestamp (optional)"
}
```

### Health Check

```http
GET /health

Response: 200 OK
```

## Integration in Agent Server

```typescript
// src/integrations/chronograph-client.ts
export class ChronographClient {
  private baseUrl: string;
  
  constructor() {
    this.baseUrl = process.env.CHRONOGRAPH_URL || 'http://chronograph:8000';
  }
  
  async submitJob(params: {
    type: string;
    payload: unknown;
    priority?: 'low' | 'normal' | 'high';
    scheduledAt?: Date;
  }): Promise<Job> {
    const response = await fetch(`${this.baseUrl}/jobs`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        type: params.type,
        payload: params.payload,
        priority: params.priority || 'normal',
        scheduled_at: params.scheduledAt?.toISOString(),
      }),
    });
    
    if (!response.ok) {
      throw new Error(`Failed to submit job: ${response.status}`);
    }
    
    return response.json();
  }
  
  async getJob(id: string): Promise<Job> {
    const response = await fetch(`${this.baseUrl}/jobs/${id}`);
    if (!response.ok) {
      throw new Error(`Failed to get job: ${response.status}`);
    }
    return response.json();
  }
}
```

## Use Cases

### 1. Long-Running Analysis

```typescript
// Agent needs to analyze large file
const job = await chronograph.submitJob({
  type: 'analyze_document',
  payload: {
    filePath: '/data/users/123/files/large-report.pdf',
    analysisType: 'summary',
  },
  priority: 'normal',
});

// Return job ID to user
return { jobId: job.id, status: 'processing' };
```

### 2. Scheduled Tasks

```typescript
// Schedule reminder
const job = await chronograph.submitJob({
  type: 'send_reminder',
  payload: {
    userId: '123',
    message: 'Meeting in 15 minutes',
  },
  scheduledAt: new Date('2026-02-08T09:45:00Z'),
});
```

### 3. Batch Operations

```typescript
// Process multiple files
const job = await chronograph.submitJob({
  type: 'batch_process',
  payload: {
    userId: '123',
    files: ['file1.pdf', 'file2.pdf', 'file3.pdf'],
    operation: 'convert_to_text',
  },
  priority: 'low', // Don't block interactive jobs
});
```

## Docker Compose Configuration

```yaml
# infra/docker/docker-compose.yaml
services:
  chronograph:
    image: ghcr.io/prem-ai/chronograph:${TAG:-latest}
    ports:
      - "127.0.0.1:8000:8000"
    env_file: .env.chronograph
    volumes:
      - cg-data:/data
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 10s
      retries: 5
    restart: unless-stopped
```

## Environment Variables

```bash
# .env.chronograph
PORT=8000
DATABASE_URL=sqlite:///data/chronograph/jobs.db
LOG_LEVEL=info
MAX_WORKERS=4
```

## Development

### Setup Submodule

```bash
# Clone with submodule
git clone --recursive https://github.com/premAI-io/prem-app

# Or init after clone
git submodule update --init --recursive

# Update submodule
git submodule update --remote
```

### Local Development

Chronograph runs automatically with Docker Compose:

```bash
pnpm dev:services  # Starts chronograph + minio
```

## Data Storage

Chronograph uses SQLite for job state:

```
/data/chronograph/
└── jobs.db
    ├── jobs table
    │   ├── id
    │   ├── type
    │   ├── status
    │   ├── payload (JSON)
    │   ├── result (JSON)
    │   ├── created_at
    │   ├── started_at
    │   └── completed_at
    └── workers table
```

## Backup

Chronograph data is backed up as part of the standard backup process:

```bash
# backup.sh includes:
rclone sync /data/chronograph/ remote:prem-backups/...
```

## Troubleshooting

### Job Stuck in Queue

```bash
# Check chronograph logs
docker compose logs chronograph

# Check job status
curl http://localhost:8000/jobs/{job-id}

# Restart chronograph
docker compose restart chronograph
```

### High Memory Usage

```bash
# Check worker count
docker compose exec chronograph ps aux

# Adjust MAX_WORKERS in .env.chronograph
```

## Future Enhancements

- **Job retries** - Automatic retry with backoff
- **Job priorities** - Better queue management
- **Job scheduling** - Cron-like scheduling
- **Job observability** - Metrics and tracing

---

*This document covers the integration interface. For Chronograph implementation details, see the [Chronograph repository](https://github.com/premAI-io/chronograph).*
