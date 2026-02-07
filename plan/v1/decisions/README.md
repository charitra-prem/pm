# Decisions

**Architecture Decision Records (ADRs)** for Prem App V1

---

## Overview

ADRs document significant architectural decisions, their context, and consequences. They provide a historical record of why the system is built the way it is.

## Active Decisions

| # | Title | Status | Date | Description |
|---|-------|--------|------|-------------|
| 001 | Use Mastra for Agent Framework | Accepted | 2026-02-07 | TypeScript-native agent framework |
| 002 | AWS as Primary Cloud Provider | Accepted | 2026-02-07 | One-click deployment via Terraform |
| 003 | bwrap + prlimit for v1 Sandboxing | Accepted | 2026-02-07 | Lightweight process isolation |
| 004 | Docker Compose as Runtime | Accepted | 2026-02-07 | Universal runtime across environments |
| 005 | SQLite on Local Disk | Accepted | 2026-02-07 | Per-user databases for V1 |

## Proposed

| # | Title | Status | Date | Description |
|---|-------|--------|------|-------------|
| 006 | gVisor/Firecracker for v2 Sandboxing | Proposed | 2026-02-07 | Stronger isolation for future versions |
| 007 | Kubernetes for Scale | Proposed | 2026-02-07 | Container orchestration for high scale |
| 008 | Postgres Migration | Proposed | 2026-02-07 | When SQLite limits reached |

## Format

Each ADR follows this structure:
- **Status** - Proposed, Accepted, Deprecated, Superseded
- **Context** - Why we needed to decide this
- **Decision** - What we decided
- **Consequences** - Trade-offs and implications

## How to Add a New ADR

1. Copy template from existing ADR
2. Use next sequential number
3. Set status to "Proposed"
4. Submit for review
5. Update status to "Accepted" after approval

---

*See individual ADR files for full details*
