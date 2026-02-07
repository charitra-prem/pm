# Features

**Status:** Active Development | **Last Updated:** 2026-02-07

---

## Core Features

| Feature | Priority | Status | Notes |
|---------|----------|--------|-------|
| Desktop Client (Mac) | High | In Progress | Tauri-based, React 19 frontend |
| Agent Server (Mastra) | High | In Progress | Hono HTTP framework, Node.js |
| Telegram Bot | High | Planned | grammY/telegraf integration |
| Sandboxed Execution | High | In Progress | bwrap + prlimit + custom local sandbox |
| File Operations | High | In Progress | Per-user workspace isolation |
| AWS One-Click Deploy | High | In Progress | Terraform module |
| Gmail Connector | Medium | Planned | OAuth-based email operations |
| Slack Connector | Medium | Planned | Read channels/DMs |
| Calendar Connector | Medium | Planned | Read/write events |
| Skills (pptx, xlsx, pdf) | Medium | Planned | Document generation |
| Web Search | Medium | Planned | Search integration |
| Chronograph Integration | Medium | Planned | Background job processing |

## Feature Details

### Desktop Client

**Description:** Native Mac application built with Tauri 2.x

**Key Capabilities:**
- Real-time chat interface with AI agents
- File upload and download
- Session management and authentication
- Settings for self-hosted server URLs
- Offline capability with local store

**Technical Stack:**
- Tauri 2.x (Rust backend)
- React 19 (frontend)
- @kortix/react-sdk for chat/agent UI
- tauri-plugin-store for encrypted storage

**User Value:** Rich, native experience with full file management

---

### Agent Server

**Description:** Mastra-based backend handling AI agent execution

**Key Capabilities:**
- Agent chat and streaming responses
- Thread and message management
- Task creation and tracking
- File operations (read/write/execute)
- Tool registry (Gmail, Slack, Calendar, etc.)
- Per-user workspace isolation

**Technical Stack:**
- Mastra agent framework
- Hono HTTP framework
- Node.js 22
- SQLite per-user databases
- S3-compatible storage (R2/S3/MinIO)

**Security Features:**
- bwrap sandboxing for code execution
- Custom local sandbox for Mastra workspace
- Resource limits (CPU, memory, disk)
- Network isolation by default
- OAuth token encryption via KMS

---

### Telegram Bot

**Description:** Bot integration for Telegram messaging platform

**Key Capabilities:**
- Message relay to agent server
- Command handling (/start, /help, /status)
- Streaming response support
- Session management

**Technical Stack:**
- Node.js with grammY or telegraf
- HTTP client to agent server
- SSE streaming to message chunks

**User Value:** Access agents from mobile devices

---

### Sandboxed Execution

**Description:** Multi-layer security for agent code execution

**Architecture Layers:**

1. **bwrap (bubblewrap)** - Process isolation
   - Linux namespaces for sandboxing
   - Network blocking by default
   - Filesystem restrictions

2. **Custom Local Sandbox** - Mastra workspace security
   - Per-user concurrency limits
   - Server-wide capacity management
   - Resource controls via systemd-run + prlimit
   - Disk quota enforcement

3. **File Sandbox Tool** - Agent file operations
   - Path validation to prevent traversal
   - Per-user workspace paths
   - Read/write/execute operations

**Security Guarantees:**
- No agent escape from sandbox
- Resource exhaustion prevention
- No API key leakage to agents
- Isolated per-user workspaces

---

### File Operations

**Description:** Per-user file storage and management

**Storage Architecture:**
```
/data/users/{user_id}/
├── files/           # Workspace files (uploads, agent-created)
├── artifacts/       # Agent outputs (pptx, pdf, xlsx)
├── settings.db      # SQLite - user preferences
├── memory.db        # SQLite - chat history, context
└── tasks.db         # SQLite - task list
```

**Operations:**
- File upload/download via desktop client
- Agent file read/write/execute
- S3-compatible object storage for large files
- Automated SQLite backups every 6 hours

---

### AWS One-Click Deployment

**Description:** Terraform module for enterprise self-hosting

**What Gets Created:**
- VPC with public subnet (or use existing)
- EC2 instance with EBS data volume
- Security group (443 inbound)
- S3 bucket for backups
- KMS key for OAuth token encryption
- Cloud-init bootstrap for Docker Compose

**Customer Experience:**
```bash
git clone https://github.com/premAI-io/prem-app
cd infra/terraform/aws
cp terraform.tfvars.example terraform.tfvars
# Edit with your values
terraform apply
# Output: app_url, ssh_command, backup_bucket
```

**Deployment Model:**
- Docker Compose as runtime (local, Prem-hosted, enterprise)
- Caddy reverse proxy with auto-TLS
- Same compose file everywhere
- No Kubernetes complexity for V1

---

### Connectors

**Description:** External service integrations via Mastra tools

**Planned Connectors:**
- **Gmail** - Send/reply/draft via OAuth
- **Slack** - Read channels and DMs
- **Calendar** - Read/write events
- **Web Search** - Search integration

**Implementation:**
- Located in `apps/server/src/mastra/tools/`
- OAuth token management with encryption
- Rate limiting and error handling
- ACI (Agent-Computer Interface) pattern

---

## Future Features (Post-V1)

### V2 - Expansion (Q2 2026)
- Windows/Linux desktop clients
- Enhanced sandboxing (gVisor/Firecracker)
- GCP/Azure deployment options
- Advanced monitoring and alerting
- Plugin system for custom agents

### V3 - Scale (Q3-Q4 2026)
- Kubernetes deployment option
- Postgres migration for horizontal scaling
- Multi-region support
- Enterprise SSO (SAML/OIDC)
- Audit logging and compliance features

---

*See [User Stories](./user-stories.md) for detailed requirements*  
*See [Roadmap](./roadmap.md) for timeline*
