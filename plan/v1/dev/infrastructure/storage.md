# Storage Architecture

**Purpose:** Data persistence, file storage, and backup strategy

---

## Overview

Prem App V1 uses a hybrid storage approach:
- **SQLite** on local disk for structured data (fast, transactional)
- **S3-compatible storage** for files and artifacts (scalable, durable)
- **Automated backups** to cloud storage every 6 hours

## Storage Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Local Disk (Docker Named Volumes)                          │
│  Persistent EBS/PD on VM                                    │
│                                                              │
│  /data/                                                     │
│  ├── users/                                                 │
│  │   ├── {user_id}/                                         │
│  │   │   ├── files/          # Workspace files              │
│  │   │   ├── artifacts/      # Agent outputs (pptx, pdf)   │
│  │   │   ├── settings.db     # SQLite - user preferences   │
│  │   │   ├── memory.db       # SQLite - chat history       │
│  │   │   └── tasks.db        # SQLite - task list          │
│  │   └── ...                                                │
│  └── chronograph/                                           │
│      └── jobs.db             # SQLite - background jobs    │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           │ Large files, artifacts
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  S3-Compatible Object Storage                               │
│                                                              │
│  • Local dev: MinIO                                         │
│  • Prem production: Cloudflare R2                           │
│  • Enterprise: Customer S3/GCS                              │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           │ Automated backups
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Backup Storage (S3/R2)                                     │
│                                                              │
│  s3://prem-backups/                                         │
│  ├── 20260207-000000/                                       │
│  │   ├── users/{user_id}/settings.db                       │
│  │   ├── users/{user_id}/memory.db                         │
│  │   └── ...                                                │
│  ├── 20260207-060000/                                       │
│  └── ... (retention: 30 days)                               │
└─────────────────────────────────────────────────────────────┘
```

## Why SQLite on Local Disk?

### Advantages

1. **Performance** - Local disk is faster than network storage
2. **Transactions** - ACID compliance for user data
3. **Simplicity** - No database server to manage
4. **Per-user isolation** - Each user has separate databases

### Trade-offs

1. **No horizontal scaling** - Single VM only (migrate to Postgres for scale)
2. **Backup complexity** - Must use `.backup` command (not raw copy)
3. **VM dependency** - Data tied to specific VM

### When to Migrate

Migrate to Postgres when:
- CPU sustained >80% (roughly 50-100 concurrent users)
- Need horizontal scaling
- Enterprise requires HA/multi-region

## Per-User Data Structure

```
/data/users/{user_id}/
├── files/                      # User workspace
│   ├── documents/
│   ├── spreadsheets/
│   └── uploads/
├── artifacts/                  # Agent-generated files
│   ├── report-2026-02-07.pptx
│   ├── analysis-2026-02-07.xlsx
│   └── summary-2026-02-07.pdf
├── settings.db                 # SQLite - user preferences
│   ├── theme (dark/light)
│   ├── notifications enabled
│   └── custom settings
├── memory.db                   # SQLite - agent memory
│   ├── conversation history
│   ├── context embeddings
│   └── agent state
└── tasks.db                    # SQLite - task management
    ├── scheduled tasks
    ├── recurring jobs
    └── task history
```

## S3-Compatible Storage

### Supported Providers

| Environment | Provider | Endpoint |
|-------------|----------|----------|
| Local dev | MinIO | `http://minio:9000` |
| Prem production | Cloudflare R2 | `https://<acct>.r2.cloudflarestorage.com` |
| Enterprise (AWS) | S3 | `https://s3.<region>.amazonaws.com` |
| Enterprise (GCP) | GCS | `https://storage.googleapis.com` |

### Configuration

```typescript
// Environment variables
STORAGE_ENDPOINT=https://your-account.r2.cloudflarestorage.com
STORAGE_ACCESS_KEY=your-access-key
STORAGE_SECRET_KEY=your-secret-key
STORAGE_BUCKET=prem-files
```

### Usage

```typescript
// Upload file
await storageClient.putObject({
  Bucket: 'prem-files',
  Key: `users/${userId}/artifacts/report.pptx`,
  Body: fileBuffer,
  ContentType: 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
});

// Download file
const response = await storageClient.getObject({
  Bucket: 'prem-files',
  Key: `users/${userId}/files/document.pdf`,
});
```

## Backup Strategy

### Automated Backups

**Frequency:** Every 6 hours via cron

**Script:** `infra/docker/backup.sh`

```bash
#!/bin/bash
# backup.sh

BACKUP_DIR="/tmp/prem-backup-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR"

# 1. Safe SQLite backups (not raw file copy)
for db in /data/users/*/settings.db /data/users/*/memory.db /data/users/*/tasks.db; do
  if [ -f "$db" ]; then
    # Use .backup command for consistency
    sqlite3 "$db" ".backup '$BACKUP_DIR/${db#/data/}'"
  fi
done

# 2. Copy other important files
rsync -av /data/chronograph/ "$BACKUP_DIR/chronograph/"

# 3. Upload to S3/R2 via rclone
rclone sync "$BACKUP_DIR" "remote:prem-backups/$(hostname)/$(date +%Y%m%d-%H%M%S)/"

# 4. Cleanup local backup
rm -rf "$BACKUP_DIR"

# 5. Prune old backups (keep 30 days)
rclone delete "remote:prem-backups/" --min-age 30d
```

### Why SQLite .backup?

SQLite files cannot be safely copied while in use:
- WAL (Write-Ahead Log) may contain uncommitted data
- Concurrent writes can corrupt copy

The `.backup` command:
- Creates consistent snapshot
- Handles WAL properly
- Safe to run while database is active

### Backup Retention

| Environment | Retention | Storage |
|-------------|-----------|---------|
| Local dev | None | N/A |
| Prem production | 30 days | Cloudflare R2 |
| Enterprise | Configurable | Customer S3 |

### Restore Procedure

```bash
# 1. List available backups
aws s3 ls s3://prem-backups/

# 2. Download backup
aws s3 cp s3://prem-backups/20260207-000000/ ./restore/ --recursive

# 3. Stop services
docker compose stop server chronograph

# 4. Restore SQLite databases
for db in ./restore/users/*/*.db; do
  sqlite3 "$db" ".restore '$db'"
  cp "$db" "/data/${db#./restore/}"
done

# 5. Restore other data
rsync -av ./restore/chronograph/ /data/chronograph/

# 6. Start services
docker compose up -d

# 7. Verify
curl http://localhost:8787/health
```

## Disaster Recovery

### RPO/RTO

| Metric | Value |
|--------|-------|
| **RPO** (Recovery Point Objective) | 6 hours (backup frequency) |
| **RTO** (Recovery Time Objective) | 30 minutes (manual restore) |

### Failure Scenarios

**VM Failure:**
1. Provision new VM (Terraform or manual)
2. Restore from latest backup
3. Update DNS to new IP

**Data Corruption:**
1. Stop services
2. Restore from backup
3. Verify data integrity
4. Start services

**Accidental Deletion:**
1. Identify backup timestamp before deletion
2. Restore specific user data
3. Merge with current data if needed

## Storage Limits

### Per-User Limits

| Resource | Default Limit | Configurable |
|----------|--------------|--------------|
| Workspace disk | 1 GB | Yes |
| SQLite databases | 100 MB each | No |
| File uploads | 100 MB per file | Yes |
| Artifacts | Unlimited (S3) | Yes |

### Server-Wide Limits

| Resource | Default Limit |
|----------|--------------|
| Total users | 10,000 (SQLite limit) |
| Concurrent sandboxes | 20 |
| Backup storage | Configurable |

## Monitoring

### Storage Metrics

```bash
# Check disk usage
df -h /data

# Check user workspace sizes
du -sh /data/users/*

# Check backup status
aws s3 ls s3://prem-backups/ | tail -5
```

### Alerts

Set up alerts for:
- Disk usage >80%
- Backup failures
- SQLite database corruption
- S3 storage costs

---

*See [Infrastructure Overview](../README.md) for architecture*  
*See [Docker Compose](../docker-compose.md) for volume configuration*  
*See [Terraform](../terraform.md) for backup bucket provisioning*
