# Agent Server

**Repository:** premAI-io/prem-agents  
**Location:** `apps/server/`  
**Technology:** Node.js 22 + Mastra + Hono

---

## Overview

The agent server is the core backend service that handles AI agent execution. Built with the Mastra framework on top of Hono HTTP framework, it provides a robust API for chat, file operations, task management, and external service integration.

## Architecture

```
apps/server/
├── src/
│   ├── index.ts              # Entry point (Hono app)
│   ├── env.ts                # Environment validation
│   ├── api/
│   │   ├── routes/           # REST endpoints
│   │   │   ├── health.ts     # GET /health, GET /ready
│   │   │   ├── agents.ts     # POST /agent/chat, /agent/stream
│   │   │   ├── threads.ts    # CRUD /threads, /messages
│   │   │   ├── tasks.ts      # CRUD /tasks
│   │   │   ├── files.ts      # Workspace file operations
│   │   │   └── settings.ts   # Per-user settings
│   │   └── middleware/       # Auth, rate limiting, errors
│   │       ├── auth.ts       # Bearer token validation
│   │       ├── rate-limit.ts
│   │       └── error-handler.ts
│   ├── mastra/
│   │   ├── index.ts          # Mastra instance + agent registry
│   │   ├── agents/
│   │   │   └── prem-agent.ts # Agent definition
│   │   ├── tools/            # Tool implementations
│   │   │   ├── file-sandbox.ts
│   │   │   ├── chronograph.ts
│   │   │   ├── web-search.ts
│   │   │   ├── gmail.ts
│   │   │   ├── slack.ts
│   │   │   ├── calendar.ts
│   │   │   └── skills.ts     # pptx, xlsx, pdf, docx
│   │   └── providers/
│   │       └── anthropic.ts  # Claude provider
│   ├── workspace/            # Per-user isolation
│   │   ├── manager.ts        # Folder isolation
│   │   ├── storage.ts        # S3-compatible client
│   │   └── sqlite.ts         # Per-user SQLite management
│   ├── auth/                 # Authentication
│   │   ├── google.ts         # Google OAuth validation
│   │   ├── supabase.ts       # Supabase JWT validation
│   │   └── kms.ts            # Encrypt/decrypt abstraction
│   ├── scripts/              # Utility scripts
│   │   ├── create-tasks.ts
│   │   └── generate-profile.ts
│   └── integrations/         # External service clients
│       ├── chronograph-client.ts
│       └── storage-client.ts
├── skills/                   # Claude skills
├── Dockerfile
├── package.json
└── .env.sample
```

## Key Technologies

- **Mastra** - Agent framework (orchestration, tools, memory)
- **Hono** - Lightweight HTTP framework
- **Node.js 22** - Runtime
- **SQLite** - Per-user databases (settings, memory, tasks)
- **S3-compatible storage** - File storage (R2/S3/MinIO/GCS)
- **Zod** - Schema validation

## API Routes

### Health & Readiness

```typescript
GET /health     # Liveness check
GET /ready      # Readiness (dependencies reachable)
```

### Agents

```typescript
POST /agent/chat      # Non-streaming chat
POST /agent/stream    # SSE streaming response
```

### Threads & Messages

```typescript
GET    /threads              # List threads
POST   /threads              # Create thread
GET    /threads/:id          # Get thread
DELETE /threads/:id          # Delete thread
GET    /threads/:id/messages # List messages
POST   /threads/:id/messages # Add message
```

### Tasks

```typescript
GET    /tasks       # List tasks
POST   /tasks       # Create task
GET    /tasks/:id   # Get task
PUT    /tasks/:id   # Update task
DELETE /tasks/:id   # Delete task
```

### Files

```typescript
GET    /files              # List files
POST   /files/upload       # Upload file
GET    /files/:path        # Download file
DELETE /files/:path        # Delete file
POST   /files/:path/exec   # Execute file (sandboxed)
```

### Settings

```typescript
GET  /settings     # Get user settings
PUT  /settings     # Update settings
```

### Authentication

```typescript
POST /auth/exchange  # Exchange OAuth code for tokens
```

## Mastra Setup

### Agent Definition

```typescript
// src/mastra/agents/prem-agent.ts
import { Agent } from '@mastra/core';

export const premAgent = new Agent({
  name: 'Prem Assistant',
  instructions: 'You are a helpful AI assistant...',
  model: anthropic('claude-3-5-sonnet-20241022'),
  tools: {
    fileSandbox,
    webSearch,
    gmail,
    slack,
    calendar,
  },
});
```

### Tool Registry

Tools are located in `src/mastra/tools/`:

```typescript
// src/mastra/tools/file-sandbox.ts
export const fileSandbox = {
  name: 'fileSandbox',
  description: 'Read, write, and execute files in user workspace',
  parameters: z.object({
    operation: z.enum(['read', 'write', 'exec']),
    path: z.string(),
    content: z.string().optional(),
  }),
  execute: async (params, context) => {
    // Validate path (prevent traversal)
    // Execute via ManagedSandbox
  },
};
```

## Workspace Isolation

### Per-User Structure

```
/data/users/{user_id}/
├── files/           # Workspace files
├── artifacts/       # Agent outputs (pptx, pdf, xlsx)
├── settings.db      # SQLite - user preferences
├── memory.db        # SQLite - chat history, context
└── tasks.db         # SQLite - task list
```

### Storage Architecture

**Local disk:** SQLite databases (fast, transactional)
**S3-compatible:** Large files, artifacts (scalable, durable)

| Environment | Provider | Endpoint |
|-------------|----------|----------|
| Local dev | MinIO | `http://minio:9000` |
| Prem production | Cloudflare R2 | `https://<acct>.r2.cloudflarestorage.com` |
| Enterprise (AWS) | S3 | `https://s3.<region>.amazonaws.com` |

## Authentication

### OAuth Token Validation

```typescript
// src/api/middleware/auth.ts
export async function authMiddleware(c: Context, next: Next) {
  const token = c.req.header('Authorization')?.replace('Bearer ', '');
  if (!token) return c.json({ error: 'Unauthorized' }, 401);
  
  // Validate with Supabase or Google
  const user = await validateToken(token);
  c.set('user', user);
  
  await next();
}
```

### KMS for Token Encryption

OAuth tokens for external services (Gmail, Slack) are encrypted:

```typescript
// src/auth/kms.ts
export async function encrypt(text: string): Promise<string> {
  if (process.env.NODE_ENV === 'production') {
    // Use cloud KMS (AWS KMS, Google Cloud KMS)
    return cloudKmsEncrypt(text);
  }
  // Dev: local key file (not for production!)
  return localEncrypt(text);
}
```

## Sandboxing

### Multi-Layer Security

**Layer 1: bwrap (bubblewrap)**
- Process isolation via Linux namespaces
- Network blocking by default
- Filesystem restrictions

**Layer 2: Custom Local Sandbox**
- Per-user concurrency limits
- Resource controls via systemd-run + prlimit
- Disk quota enforcement

**Layer 3: File Sandbox Tool**
- Path validation (prevent directory traversal)
- Per-user workspace enforcement

### Implementation

```typescript
// src/mastra/tools/file-sandbox.ts
import { ManagedSandbox } from '../../workspace/sandbox';

const sandbox = new ManagedSandbox({
  maxConcurrentPerUser: 3,
  maxConcurrentGlobal: 20,
  memoryLimit: '512M',
  cpuQuota: '100%',
  diskQuota: '1G',
});

export const fileSandbox = {
  execute: async (params, context) => {
    const userId = context.user.id;
    const workspacePath = `/data/users/${userId}`;
    
    // Validate path is within workspace
    const resolvedPath = path.resolve(workspacePath, params.path);
    if (!resolvedPath.startsWith(workspacePath)) {
      throw new Error('Path traversal detected');
    }
    
    // Execute via sandbox
    return sandbox.execute({
      command: params.operation,
      args: [resolvedPath],
      userId,
    });
  },
};
```

See [Sandboxing](./sandboxing.md) for detailed documentation.

## Development

### Environment Setup

```bash
cp .env.sample .env
# Edit with your values
```

### .env.sample

```bash
# Server
PORT=8787
NODE_ENV=development

# Database
DATABASE_URL=sqlite:///data/users/%USER_ID%/memory.db

# Storage
STORAGE_ENDPOINT=http://localhost:9000
STORAGE_ACCESS_KEY=minioadmin
STORAGE_SECRET_KEY=minioadmin
STORAGE_BUCKET=prem-files

# Auth
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key
GOOGLE_CLIENT_ID=your-google-client-id

# AI
ANTHROPIC_API_KEY=your-anthropic-key

# Chronograph
CHRONOGRAPH_URL=http://localhost:8000
```

### Running Locally

```bash
# Start dependencies (MinIO, Chronograph)
docker compose -f ../../infra/docker/docker-compose.override.yaml up minio chronograph

# Start server with hot reload
pnpm dev:server
```

### Testing

```bash
# Run tests
pnpm test

# Type check
pnpm typecheck
```

---

*See [API Routes](./api-routes.md) for detailed endpoint documentation*  
*See [Mastra Setup](./mastra-setup.md) for agent configuration*  
*See [Workspace](./workspace.md) for per-user isolation*  
*See [Sandboxing](./sandboxing.md) for security implementation*
