# Docker Compose Configuration

**Purpose:** Universal runtime for all environments

---

## Overview

Docker Compose is the production runtime for Prem App V1. The same `docker-compose.yaml` runs in:
- Local development (with `docker-compose.override.yaml`)
- Prem's managed production servers
- Enterprise customer VPCs

Only `.env` files and TLS configuration differ between environments.

## Production Configuration

### docker-compose.yaml

```yaml
version: '3.8'

services:
  caddy:
    image: caddy:2-alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile
      - caddy-data:/data
    depends_on:
      - server
      - chronograph
    restart: unless-stopped
    networks:
      - prem-network

  server:
    image: ghcr.io/prem-ai/prem-server:${TAG:-latest}
    ports:
      - "127.0.0.1:8787:8787"
    env_file: .env.server
    environment:
      - CHRONOGRAPH_URL=http://chronograph:8000
      - NODE_ENV=production
    volumes:
      - server-data:/data
    depends_on:
      chronograph:
        condition: service_healthy
    restart: unless-stopped
    networks:
      - prem-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8787/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  chronograph:
    image: ghcr.io/prem-ai/chronograph:${TAG:-latest}
    ports:
      - "127.0.0.1:8000:8000"
    env_file: .env.chronograph
    volumes:
      - cg-data:/data
    restart: unless-stopped
    networks:
      - prem-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 10s
      timeout: 5s
      retries: 5

  bot:
    image: ghcr.io/prem-ai/prem-bot:${TAG:-latest}
    env_file: .env.bot
    environment:
      - AGENT_SERVER_URL=http://server:8787
    depends_on:
      server:
        condition: service_healthy
    restart: unless-stopped
    networks:
      - prem-network

volumes:
  caddy-data:
    driver: local
  server-data:
    driver: local
  cg-data:
    driver: local

networks:
  prem-network:
    driver: bridge
```

### Caddyfile

```caddyfile
# infra/docker/Caddyfile
{
    auto_https off
}

api.prem.app {
    reverse_proxy localhost:8787
}

cg.prem.app {
    reverse_proxy localhost:8000
}
```

## Local Development Configuration

### docker-compose.override.yaml

```yaml
version: '3.8'

services:
  caddy:
    profiles: ["production"]          # Skip Caddy in dev

  server:
    build:
      context: ../..
      dockerfile: apps/server/Dockerfile
    ports:
      - "8787:8787"                   # Expose directly (no Caddy)
    volumes:
      - ../../apps/server/src:/repo/apps/server/src   # Hot reload
      - server-data:/data
    environment:
      - NODE_ENV=development
      - STORAGE_ENDPOINT=http://minio:9000
      - STORAGE_ACCESS_KEY=minioadmin
      - STORAGE_SECRET_KEY=minioadmin
      - STORAGE_BUCKET=prem-files
    command: pnpm dev                  # Hot reload mode

  chronograph:
    build:
      context: ../..
      dockerfile: infra/docker/Dockerfile.chronograph
    ports:
      - "8000:8000"
    volumes:
      - ../../apps/chronograph/src:/app/src   # Hot reload
      - cg-data:/data

  bot:
    build:
      context: ../..
      dockerfile: apps/bot/Dockerfile
    volumes:
      - ../../apps/bot/src:/app/src   # Hot reload
    environment:
      - NODE_ENV=development

  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    ports:
      - "9000:9000"                   # S3 API
      - "9001:9001"                   # Console
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    volumes:
      - minio-data:/data
    networks:
      - prem-network

volumes:
  minio-data:
    driver: local
```

## Service Details

### Caddy (Reverse Proxy)

**Purpose:** TLS termination and reverse proxy

**Production:**
- Terminates TLS with Let's Encrypt
- Routes `api.prem.app` → server
- Routes `cg.prem.app` → chronograph

**Development:**
- Skipped (services exposed directly)
- Access server at `http://localhost:8787`

### Server (Mastra Backend)

**Purpose:** Agent server and API

**Ports:**
- `8787` - HTTP API

**Volumes:**
- `server-data:/data` - User workspaces and SQLite

**Dependencies:**
- chronograph (healthcheck)

**Healthcheck:**
- `GET /health` - Liveness
- `GET /ready` - Readiness (checks chronograph)

### Chronograph

**Purpose:** Background job processing

**Ports:**
- `8000` - HTTP API

**Volumes:**
- `cg-data:/data` - Job data and SQLite

**Healthcheck:**
- `GET /health` - Liveness

### Bot (Telegram)

**Purpose:** Telegram bot relay

**No exposed ports** - uses Telegram Bot API

**Dependencies:**
- server (healthcheck)

### MinIO (Local Dev Only)

**Purpose:** S3-compatible storage for local development

**Ports:**
- `9000` - S3 API
- `9001` - Web console

**Credentials:**
- Access Key: `minioadmin`
- Secret Key: `minioadmin`

## Volume Management

### Persistent Data

```
server-data:/data/
├── users/
│   ├── {user_id_1}/
│   │   ├── files/
│   │   ├── artifacts/
│   │   ├── settings.db
│   │   ├── memory.db
│   │   └── tasks.db
│   └── {user_id_2}/
│       └── ...
└── tmp/

cg-data:/data/
└── chronograph/
    └── jobs.db
```

### Backup Strategy

See [Storage](./storage.md) for backup automation.

## Environment Files

### .env.server

```bash
# Server
PORT=8787
NODE_ENV=production

# Database
DATABASE_URL=sqlite:///data/users/%USER_ID%/memory.db

# Storage
STORAGE_ENDPOINT=https://your-account.r2.cloudflarestorage.com
STORAGE_ACCESS_KEY=your-access-key
STORAGE_SECRET_KEY=your-secret-key
STORAGE_BUCKET=prem-files

# Auth
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key
JWT_SECRET=your-jwt-secret

# AI
ANTHROPIC_API_KEY=your-anthropic-key

# Chronograph
CHRONOGRAPH_URL=http://chronograph:8000

# Sandbox
SANDBOX_MAX_CONCURRENT_PER_USER=3
SANDBOX_MAX_CONCURRENT_GLOBAL=20
```

### .env.chronograph

```bash
# Chronograph
PORT=8000
DATABASE_URL=sqlite:///data/chronograph/jobs.db
```

### .env.bot

```bash
# Telegram
TELEGRAM_BOT_TOKEN=your-bot-token

# Agent Server
AGENT_SERVER_URL=http://server:8787
```

## Commands

### Production

```bash
# Start production stack
docker compose -f docker-compose.yaml up -d

# View logs
docker compose logs -f server

# Restart service
docker compose restart server

# Pull new images
docker compose pull
docker compose up -d
```

### Development

```bash
# Start dev stack (auto-loads override)
docker compose up -d

# Or with pnpm
pnpm dev:services

# View logs
docker compose logs -f server

# Rebuild after dependency changes
docker compose up -d --build
```

## Troubleshooting

### Service Won't Start

```bash
# Check logs
docker compose logs server

# Check health
curl http://localhost:8787/health

# Restart with fresh volumes
docker compose down -v
docker compose up -d
```

### Port Conflicts

```bash
# Check what's using port 8787
lsof -i :8787

# Kill process or change port in override
```

### Volume Issues

```bash
# List volumes
docker volume ls

# Inspect volume
docker volume inspect prem-app_server-data

# Clean up unused volumes
docker volume prune
```

---

*See [Infrastructure Overview](../README.md) for architecture*  
*See [Storage](./storage.md) for backup configuration*
