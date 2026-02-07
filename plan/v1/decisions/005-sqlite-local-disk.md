# ADR 005: SQLite on Local Disk for V1

## Status
Accepted

## Context

We need a database solution for:
- User settings and preferences
- Chat history and agent memory
- Task lists and background jobs

Requirements:
- Fast read/write (agents access frequently)
- Per-user isolation
- Simple to operate (no DBA needed)
- Works with Docker Compose
- Cost-effective

Considered options:
- **SQLite** - Fast, simple, per-user files, no network overhead
- **Postgres** - Industry standard, but requires separate service
- **Turso/LibSQL** - Distributed SQLite, adds complexity
- **DynamoDB** - AWS-specific, eventual consistency issues

## Decision

Use SQLite on local disk for V1, with per-user database files.

## Consequences

**Pros:**
- Fast (local disk, no network)
- Simple (no separate service)
- ACID transactions
- Per-user isolation (separate files)
- Works with Docker Compose persistent volumes
- Free

**Cons:**
- Single VM only (no horizontal scaling)
- Backup complexity (must use .backup command)
- Write contention (one writer per database)
- Limited concurrent connections

**Mitigations:**
- Vertical scaling for V1 (larger VMs)
- Automated backups every 6 hours
- Per-user databases reduce contention
- Migration path to Postgres documented

## Architecture

```
/data/users/{user_id}/
├── settings.db     # User preferences
├── memory.db       # Chat history, embeddings
└── tasks.db        # Task lists
```

## Migration Path

When to migrate to Postgres:
- CPU sustained >80% (roughly 50-100 concurrent users)
- Need horizontal scaling
- Enterprise requires HA/multi-region

Migration process:
1. Export SQLite to SQL dump
2. Import to Postgres
3. Update connection strings
4. Deploy with multiple instances behind ALB

## Notes

- Use `sqlite3 .backup` for safe backups (not raw copy)
- WAL mode for better concurrency
- Each user has separate databases (isolation + performance)
- Chronograph has its own SQLite for job queue

## Related

- [Storage Architecture](../../dev/infrastructure/storage.md)
- [Workspace Isolation](../../dev/server/workspace.md)
