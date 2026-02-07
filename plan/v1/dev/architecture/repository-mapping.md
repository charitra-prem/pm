# Repository Mapping

**Purpose:** How the 4 repositories map to the architecture

---

## Repository Overview

| Repository | Architecture Location | Type | Purpose |
|------------|---------------------|------|---------|
| **premAI-io/premapp** | `apps/desktop/` | Core | Tauri desktop client (Mac) |
| **premAI-io/prem-agents** | `apps/server/` + `apps/bot/` | Core | Mastra agent backend + Telegram bot |
| **premAI-io/chronograph** | `apps/chronograph/` | Submodule | Python background job service |
| **premAI-io/premapp-connectors** | `apps/server/src/mastra/tools/` | External | ACI connectors (Gmail, Slack, Calendar) |

## Detailed Mapping

### premAI-io/premapp → apps/desktop/

**What it is:** Tauri 2.x desktop application for Mac

**Key Files:**
```
apps/desktop/
├── src/                      # React 19 frontend
│   ├── lib/
│   │   └── config.ts         # Server URL resolution
│   ├── env.ts                # Environment validation
│   └── ...
├── src-tauri/
│   └── src/
│       └── auth_server.rs    # Local OAuth callback server
├── .env.sample
└── ...
```

**Integration Points:**
- Uses `@kortix/react-sdk` for chat/agent UI
- Communicates with `apps/server/` via REST API
- Stores tokens via `tauri-plugin-store`

**Development:**
```bash
pnpm dev:desktop    # Start Tauri dev mode
```

---

### premAI-io/prem-agents → apps/server/ + apps/bot/

**What it is:** Node.js backend with Mastra framework and Telegram bot

**Server Structure:**
```
apps/server/
├── src/
│   ├── index.ts              # Entry point (Hono app)
│   ├── api/
│   │   ├── routes/           # REST endpoints
│   │   │   ├── health.ts
│   │   │   ├── agents.ts
│   │   │   ├── threads.ts
│   │   │   ├── tasks.ts
│   │   │   ├── files.ts
│   │   │   └── settings.ts
│   │   └── middleware/       # Auth, rate limiting
│   ├── mastra/
│   │   ├── index.ts          # Mastra instance
│   │   ├── agents/           # Agent definitions
│   │   ├── tools/            # Tools (connectors go here)
│   │   └── providers/        # LLM providers
│   ├── workspace/            # Per-user isolation
│   ├── auth/                 # OAuth, JWT, KMS
│   └── integrations/         # External service clients
├── Dockerfile
└── package.json
```

**Bot Structure:**
```
apps/bot/
├── src/
│   ├── index.ts              # Bot entry point
│   ├── bot.ts                # grammY/telegraf setup
│   ├── handlers/             # Message handlers
│   └── relay/                # Server communication
├── Dockerfile
└── package.json
```

**Integration Points:**
- Desktop client via REST API
- Chronograph via HTTP
- Telegram Bot API
- External services via OAuth

**Development:**
```bash
pnpm dev:server     # Start Mastra server
pnpm dev:bot        # Start Telegram bot
```

---

### premAI-io/chronograph → apps/chronograph/

**What it is:** Python background job processing service

**Type:** Git submodule (not part of pnpm workspace)

**Structure:**
```
apps/chronograph/          # Git submodule
├── src/                    # Python FastAPI app
├── Dockerfile
└── requirements.txt
```

**Integration Points:**
- Agent server calls Chronograph API for background jobs
- Shared data volume for SQLite access
- Health endpoint for Docker Compose

**Development:**
```bash
# Chronograph runs in Docker Compose
pnpm dev:services   # Starts chronograph + minio
```

**Note:** Documented as interface/contract, not implementation. See [Chronograph docs](../chronograph/).

---

### premAI-io/premapp-connectors → apps/server/src/mastra/tools/

**What it is:** ACI (Agent-Computer Interface) connectors for external services

**Mapping:**
```
apps/server/src/mastra/tools/
├── gmail.ts              # From premapp-connectors
├── slack.ts              # From premapp-connectors
├── calendar.ts           # From premapp-connectors
├── web-search.ts
├── chronograph.ts
└── file-sandbox.ts       # Local tool
```

**Integration Method:**

The connectors can be integrated as:

1. **Git submodule** (like chronograph)
2. **NPM package** (if published)
3. **Copied during build** (CI/CD step)
4. **Direct integration** (code in prem-agents repo)

**Current Approach:** TBD - needs decision on whether connectors are:
- Separate repo with automated sync
- Part of prem-agents repo
- Published as npm packages

**Tool Interface:**

All tools implement Mastra's tool interface:

```typescript
interface Tool {
  name: string;
  description: string;
  parameters: z.ZodSchema;
  execute: (params: any, context: ToolContext) => Promise<any>;
}
```

---

## Cross-Repository Dependencies

### Build Dependencies

```
premapp (desktop)
├── depends on: prem-agents (API contract)
└── uses: @kortix/react-sdk

prem-agents (server)
├── depends on: chronograph (API contract)
├── depends on: premapp-connectors (tools)
└── uses: Mastra, Hono

chronograph
└── independent (called by prem-agents)

premapp-connectors
└── consumed by: prem-agents
```

### Development Workflow

**Option 1: Monorepo with Submodules (Current Plan)**

```bash
# Clone with all submodules
git clone --recursive https://github.com/premAI-io/prem-app

# Or clone then init submodules
git clone https://github.com/premAI-io/prem-app
git submodule update --init --recursive

# Update submodules
git submodule update --remote
```

**Pros:**
- Single clone gets everything
- Version locking via submodule commits
- Clear dependency graph

**Cons:**
- Submodule complexity
- Need to commit submodule updates

**Option 2: Separate Clones (Alternative)**

```bash
# Clone each repo separately
git clone https://github.com/premAI-io/prem-app
git clone https://github.com/premAI-io/prem-agents
git clone https://github.com/premAI-io/chronograph
git clone https://github.com/premAI-io/premapp-connectors

# Use relative paths or environment variables
```

**Pros:**
- No submodule complexity
- Independent versioning

**Cons:**
- Multiple clones to manage
- No atomic commits across repos

---

## Documentation Strategy

### Document Interfaces, Not Implementations

For external repos, document:
- **API contracts** (what the server expects from chronograph)
- **Tool interfaces** (what connectors must implement)
- **Deployment dependencies** (env vars, health checks)

Link to external repos for implementation details.

### Example: Chronograph Integration

**In Prem App docs:**
```markdown
## Chronograph Integration

Chronograph provides background job processing via HTTP API.

### API Contract
- Endpoint: `http://chronograph:8000`
- Health: `GET /health`
- Submit Job: `POST /jobs`

### Environment Variables
- `CHRONOGRAPH_URL` - URL to chronograph service

### Deployment
Chronograph runs as Docker container in compose stack.
See [Chronograph repo](https://github.com/premAI-io/chronograph) for implementation.
```

---

*See [Architecture Overview](./overview.md) for system architecture*  
*See [Desktop](../desktop/), [Server](../server/), [Bot](../bot/) docs for component details*
