# Prem App V1 - Product Documentation

**Product Version:** V1  
**Last Updated:** 2026-02-07  
**Status:** Active Development

---

## What is Prem App?

Prem App is an AI-powered desktop application (Mac first) with server-side agent execution. It combines a Tauri-based desktop client with a Mastra agent backend, enabling users to interact with AI agents through multiple channels while maintaining enterprise-grade security.

## Key Value Propositions

1. **Multi-Channel Access** - Use agents via desktop app, Telegram bot, or planned Slack/WhatsApp integrations
2. **Secure Agent Execution** - Sandboxed code execution with resource limits and isolation
3. **Enterprise Self-Hosting** - One-click deployment to customer's own cloud (AWS/GCP/Azure)
4. **Persistent Workspace** - Per-user file storage and SQLite databases with automated backups

## Product Structure

This documentation is organized into two main sections:

### [Product Docs](./product/) - What We're Building
- Product direction, features, and user needs
- Roadmap and milestones
- User stories and personas

### [Developer Docs](./dev/) - How to Build It
- Architecture and system design
- Development guides for each layer (desktop, server, bot, infrastructure)
- Operations and deployment procedures

## Quick Navigation

| Section | Description |
|---------|-------------|
| [Product Overview](./product/README.md) | Product direction and strategy |
| [Features](./product/features.md) | What we're building |
| [User Stories](./product/user-stories.md) | Who it's for and why |
| [Roadmap](./product/roadmap.md) | Timeline and milestones |
| [Architecture](./dev/architecture/overview.md) | System design |
| [Desktop Client](./dev/desktop/README.md) | Tauri app development |
| [Agent Server](./dev/server/README.md) | Mastra backend development |
| [Infrastructure](./dev/infrastructure/README.md) | Deployment and operations |

## Repositories

This project spans multiple repositories:

- **premAI-io/premapp** - Tauri desktop client
- **premAI-io/prem-agents** - Mastra agent backend (integrated as `apps/server/`)
- **premAI-io/chronograph** - Python background job service (git submodule)
- **premAI-io/premapp-connectors** - ACI connectors for external integrations

## Status Dashboard

| Component | Status | Last Updated |
|-----------|--------|--------------|
| Product Spec | Active | 2026-02-07 |
| Architecture | Active | 2026-02-07 |
| Desktop Client | In Progress | 2026-02-07 |
| Agent Server | In Progress | 2026-02-07 |
| Telegram Bot | Planned | 2026-02-07 |
| Infrastructure | In Progress | 2026-02-07 |

---

*For technical implementation details, see [Developer Documentation](./dev/)*  
*For architecture decisions, see [Decisions](./decisions/)*
