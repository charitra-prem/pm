# Developer Documentation

**Purpose:** Technical implementation guides for each layer of Prem App V1

---

## Overview

This documentation covers the technical implementation of Prem App V1, organized by architectural layers. Each section provides:
- Architecture overview
- Development setup
- Key implementation details
- Integration points

## Repository Structure

This project spans multiple repositories:

```
prem-app/ (monorepo)
├── apps/
│   ├── desktop/        → premAI-io/premapp (Tauri client)
│   ├── server/         → premAI-io/prem-agents (Mastra backend)
│   ├── bot/            → Telegram bot (part of prem-agents or separate)
│   └── chronograph/    → premAI-io/chronograph (git submodule)
├── packages/
│   ├── contracts/      → Zod schemas for non-SDK routes
│   ├── store/          → TinyBase store definitions
│   ├── ui/             → Shared React components
│   └── utils/          → Shared utilities
├── infra/
│   ├── docker/         → Docker Compose configs
│   ├── deploy/         → Deployment scripts
│   └── terraform/      → One-click provisioning
└── plugins/            → Tauri plugins
```

**External Dependencies:**
- **premapp-connectors** → Implements Mastra tools (Gmail, Slack, Calendar)
- **@kortix/react-sdk** → Chat, agent, streaming UI components

## Documentation Sections

### [Architecture](./architecture/)
- [Overview](./architecture/overview.md) - System architecture and component interactions
- [Deployment Model](./architecture/deployment-model.md) - Docker Compose approach
- [Repository Mapping](./architecture/repository-mapping.md) - How repos map to architecture

### [Desktop Client](./desktop/)
- [Overview](./desktop/README.md) - Tauri app architecture
- [Configuration](./desktop/configuration.md) - Server URL resolution, environment setup
- [SDK Integration](./desktop/sdk-integration.md) - Kortix SDK usage
- [Authentication](./desktop/authentication.md) - OAuth flow implementation
- [Build & Deployment](./desktop/build-deployment.md) - CI/CD, signing, releases

### [Agent Server](./server/)
- [Overview](./server/README.md) - Mastra backend architecture
- [API Routes](./server/api-routes.md) - REST endpoints
- [Mastra Setup](./server/mastra-setup.md) - Agent registry, tools, providers
- [Workspace](./server/workspace.md) - Per-user isolation, SQLite, storage
- [Authentication](./server/authentication.md) - OAuth, JWT, KMS
- [Sandboxing](./server/sandboxing.md) - bwrap and custom local sandbox

### [Telegram Bot](./bot/)
- [Overview](./bot/README.md) - Bot architecture
- [Setup](./bot/setup.md) - Configuration and deployment
- [Relay](./bot/relay.md) - Server communication

### [Chronograph](./chronograph/)
- [Overview](./chronograph/README.md) - Integration notes
- [API Contract](./chronograph/api-contract.md) - Interface between server and chronograph

### [Infrastructure](./infrastructure/)
- [Overview](./infrastructure/README.md) - Infrastructure architecture
- [Docker Compose](./infrastructure/docker-compose.md) - Local and production configs
- [Terraform](./infrastructure/terraform.md) - Enterprise one-click provisioning
- [Storage](./infrastructure/storage.md) - S3/R2, backups, retention
- [Secrets](./infrastructure/secrets.md) - KMS, environment management

### [Operations](./operations/)
- [Overview](./operations/README.md) - Operations guide
- [Deployment](./operations/deployment.md) - Deploy procedures
- [Monitoring](./operations/monitoring.md) - Health checks, logs, alerts
- [Troubleshooting](./operations/troubleshooting.md) - Common issues
- [Runbook](./operations/runbook.md) - Emergency procedures

## Quick Start for Developers

### Prerequisites
- Node.js 22+
- pnpm
- Rust (for Tauri)
- Docker

### Local Development

```bash
# Clone the monorepo
git clone https://github.com/premAI-io/prem-app
cd prem-app

# Initialize submodules
git submodule update --init --recursive

# Install dependencies
pnpm install

# Start services (Docker Compose)
pnpm dev:services

# In another terminal, start the server
pnpm dev:server

# In another terminal, start the desktop app
pnpm dev:desktop
```

### Environment Setup

Copy environment templates:

```bash
cp apps/desktop/.env.sample apps/desktop/.env
cp apps/server/.env.sample apps/server/.env
cp apps/bot/.env.sample apps/bot/.env
```

Edit with your values (API keys, database URLs, etc.)

---

*For product direction, see [Product Documentation](../product/)*  
*For architecture decisions, see [Decisions](../decisions/)*
