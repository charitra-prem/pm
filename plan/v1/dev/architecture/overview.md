# Architecture Overview

**Purpose:** High-level system architecture and component interactions

---

## System Overview

Prem App V1 is a multi-component system consisting of:

1. **Desktop Client** - Tauri-based Mac application
2. **Agent Server** - Mastra-based Node.js backend
3. **Telegram Bot** - Node.js bot service
4. **Chronograph** - Python background job service (submodule)
5. **Infrastructure** - Docker Compose + Terraform

```
┌─────────────────────────────────────────────────────────────┐
│                        Clients                               │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │   Desktop    │  │   Telegram   │  │    Slack     │      │
│  │   (Mac)      │  │     Bot      │  │   (Future)   │      │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘      │
└─────────┼─────────────────┼─────────────────┼──────────────┘
          │                 │                 │
          └─────────────────┼─────────────────┘
                            │ HTTPS
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                     API Server                               │
│              (Mastra + Hono on Node.js)                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │    Auth      │  │    Agent     │  │    Files     │      │
│  │   (OAuth)    │  │   (Mastra)   │  │  (Sandbox)   │      │
│  └──────────────┘  └──────┬───────┘  └──────────────┘      │
└───────────────────────────┼─────────────────────────────────┘
                            │
          ┌─────────────────┼─────────────────┐
          │                 │                 │
          ▼                 ▼                 ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│ Chronograph  │  │   Storage    │  │    Tools     │
│  (Python)    │  │  (S3/R2/     │  │  (Gmail,     │
│              │  │   SQLite)    │  │   Slack...)  │
└──────────────┘  └──────────────┘  └──────────────┘
```

## Component Details

### Desktop Client (apps/desktop/)

**Repository:** premAI-io/premapp

**Technology Stack:**
- Tauri 2.x (Rust backend)
- React 19 (frontend)
- @kortix/react-sdk (chat/agent UI)
- tauri-plugin-store (encrypted storage)

**Key Responsibilities:**
- User interface for chat and file management
- OAuth authentication flow
- Server URL configuration (self-hosted support)
- Local state management

**Integration Points:**
- Communicates with Agent Server via REST API
- Uses Kortix SDK for all chat/agent operations
- Stores tokens in encrypted app data directory

---

### Agent Server (apps/server/)

**Repository:** premAI-io/prem-agents

**Technology Stack:**
- Node.js 22
- Mastra agent framework
- Hono HTTP framework
- SQLite (per-user databases)
- S3-compatible storage

**Key Responsibilities:**
- AI agent execution and management
- Thread and message handling
- File operations (sandboxed)
- Tool registry (Gmail, Slack, Calendar)
- Authentication and authorization

**Integration Points:**
- Desktop client via REST API
- Chronograph via HTTP API
- S3/R2 for file storage
- External services via OAuth

---

### Telegram Bot (apps/bot/)

**Repository:** Part of prem-agents or separate

**Technology Stack:**
- Node.js
- grammY or telegraf framework

**Key Responsibilities:**
- Message handling from Telegram
- Command processing (/start, /help, /status)
- Relay messages to Agent Server
- Stream responses back to users

**Integration Points:**
- Telegram Bot API (webhooks)
- Agent Server via HTTP

---

### Chronograph (apps/chronograph/)

**Repository:** premAI-io/chronograph (git submodule)

**Technology Stack:**
- Python 3.12
- FastAPI or similar

**Key Responsibilities:**
- Background job processing
- Task scheduling
- Long-running operations

**Integration Points:**
- Agent Server via HTTP API
- Shared data volume for SQLite

---

### Infrastructure

**Technology Stack:**
- Docker Compose (runtime)
- Terraform (provisioning)
- Caddy (reverse proxy + TLS)
- AWS/GCP/Azure (cloud providers)

**Key Responsibilities:**
- Container orchestration (Docker Compose)
- One-click enterprise deployment (Terraform)
- SSL/TLS termination (Caddy)
- Backup automation

---

## Data Flow

### User Request Flow

```
1. User sends message via Desktop or Telegram
2. Client authenticates with Bearer token
3. Agent Server receives request
4. Server loads user context (settings, memory)
5. Mastra processes message with agent
6. Agent may:
   - Execute sandboxed code (bwrap)
   - Access files (file-sandbox tool)
   - Call external APIs (connectors)
   - Query Chronograph (background jobs)
7. Response streamed back to client
8. Conversation history saved to SQLite
```

### File Operation Flow

```
1. Agent requests file operation
2. file-sandbox.ts validates path (prevents traversal)
3. If execution needed:
   - ManagedSandbox wraps command
   - systemd-run sets resource limits
   - bwrap creates isolated namespace
4. Operation executed in user workspace
5. Result returned to agent
```

### Authentication Flow

```
1. User clicks "Sign in"
2. Desktop app starts local server (port 9876)
3. Opens browser to OAuth provider (Google/Supabase)
4. User authenticates
5. Redirected to localhost:9876/callback
6. Desktop app exchanges code for tokens
7. Tokens stored in encrypted app data
8. Subsequent requests use Bearer token
```

---

## Repository Mapping

| Repository | Architecture Location | Purpose |
|------------|---------------------|---------|
| premAI-io/premapp | apps/desktop/ | Tauri desktop client |
| premAI-io/prem-agents | apps/server/ + apps/bot/ | Mastra backend + Telegram bot |
| premAI-io/chronograph | apps/chronograph/ | Python job service (submodule) |
| premAI-io/premapp-connectors | apps/server/src/mastra/tools/ | External service connectors |

---

## Deployment Architecture

### Runtime Model

**Docker Compose is the production runtime.** The same compose file runs:
- Local development (with override for hot reload)
- Prem's managed servers
- Enterprise customer VPCs

```
VM (persistent disk)
├── Caddy (reverse proxy, TLS)
├── Docker Compose
│   ├── server (Mastra backend)
│   ├── chronograph (Python jobs)
│   ├── bot (Telegram)
│   └── volumes
│       ├── server-data (/data/users/)
│       └── cg-data (/data/chronograph/)
└── Cron (backup.sh → S3/R2)
```

### Why Docker Compose (Not Kubernetes)

| Concern | Docker Compose | Kubernetes |
|---------|---------------|------------|
| Per-user SQLite | Works natively | Requires EFS/PVC |
| Cost | $9-43/month | $230-360/month |
| Complexity | Low | High |
| Dev-prod parity | Near-perfect | Poor |

**When to upgrade:** CPU >80% sustained (~50-100 concurrent users)

---

## Security Architecture

### Layers

1. **Network** - Security groups (443 inbound only)
2. **Application** - API auth, rate limiting
3. **Execution** - Sandboxed agent processes (bwrap)
4. **Data** - Encrypted backups, KMS for OAuth tokens

### Sandboxing

**bwrap (bubblewrap)** - Process isolation
- Linux namespaces
- Network blocking
- Filesystem restrictions

**Custom Local Sandbox** - Mastra workspace security
- Per-user concurrency limits
- Resource controls (systemd-run + prlimit)
- Disk quotas

---

## Scaling Path

| Signal | Action |
|--------|--------|
| VM CPU >80% | Vertical scale (larger instance) |
| >50 concurrent users | Migrate SQLite → Postgres |
| Need horizontal scaling | Add ALB + multiple instances |
| Enterprise requires K8s | Add infra/k8s/ |

---

*See [Deployment Model](./deployment-model.md) for detailed deployment architecture*  
*See [Repository Mapping](./repository-mapping.md) for repo details*
