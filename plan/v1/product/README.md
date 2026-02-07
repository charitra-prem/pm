# Product Overview

**Purpose:** Define the product direction and strategy for Prem App V1

---

## Vision

Prem App enables knowledge workers to leverage AI agents securely across multiple channels, with full control over their data through self-hosted or managed deployments.

## Target Users

### Primary: Knowledge Workers
- Product managers, analysts, developers
- Need AI assistance with file operations, research, and task automation
- Value security and data privacy

### Secondary: Enterprise IT
- Need to deploy AI tools within their infrastructure
- Require compliance and audit capabilities
- Want one-click deployment to their cloud accounts

## Core Product Pillars

### 1. Multi-Channel Access
Users can interact with agents through their preferred interface:
- **Desktop App** (Mac first) - Rich UI with file management
- **Telegram Bot** - Mobile and desktop messaging
- **Future:** Slack, WhatsApp, web client

### 2. Secure Execution
Every agent action is sandboxed and controlled:
- Code execution in isolated environments (bwrap)
- Resource limits (CPU, memory, disk)
- Network isolation by default
- Per-user workspace isolation

### 3. Data Ownership
Users maintain full control:
- Self-hosted option (enterprise)
- Managed option (Prem-hosted)
- Per-user file storage and databases
- Automated encrypted backups

### 4. Extensibility
Agents can connect to external services:
- Gmail, Slack, Calendar (via connectors)
- Custom tools via Mastra framework
- File operations (read, write, execute)

## Product Boundaries

### In Scope (V1)
- Desktop app (Mac)
- Agent server with Mastra
- Telegram bot
- File operations and sandboxed execution
- AWS one-click deployment
- Basic connectors (Gmail, Slack, Calendar)

### Out of Scope (V1)
- Windows/Linux desktop clients
- Kubernetes deployment
- Advanced sandboxing (gVisor/Firecracker)
- Multi-region deployments
- Plugin marketplace

### Future (V2+)
- Windows/Linux clients
- Enhanced sandboxing
- Postgres migration for scale
- Kubernetes support
- Advanced monitoring and observability

## Success Metrics

- **Adoption:** 5-10 private beta users (MVP)
- **Security:** Zero sandbox escapes
- **Reliability:** 99.9% uptime for managed deployments
- **Performance:** <2s response time for agent actions

## Related Documentation

- [Features](./features.md) - Detailed feature list
- [User Stories](./user-stories.md) - User requirements
- [Roadmap](./roadmap.md) - Timeline and milestones
- [Architecture](../dev/architecture/overview.md) - Technical implementation
