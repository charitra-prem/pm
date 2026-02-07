# Deployment Model

**Purpose:** Docker Compose as the universal runtime

---

## Core Principle

**Docker Compose is the production runtime.** The same `docker-compose.yaml` runs:
- Local development (with override for hot reload, MinIO)
- Prem's managed production servers
- Enterprise customer VPCs

The only differences between environments are:
- `.env` files (configuration)
- Whether Caddy terminates TLS
- Storage backend (MinIO local vs R2/S3 production)

## Architecture Diagram

```
┌──────────────────────────────────────────────────────────────┐
│  VM (persistent disk, persistent process)                     │
│                                                                │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │  Caddy (reverse proxy + auto-TLS via Let's Encrypt)      │ │
│  │  api.prem.app → :8787    cg.prem.app → :8000             │ │
│  └──────────────────────────┬───────────────────────────────┘ │
│                              │                                 │
│  ┌───────────────────────────┼───────────────────────────────┐│
│  │  Docker Compose            │                               ││
│  │  ┌─────────┐  ┌───────────┴──┐  ┌──────────────┐         ││
│  │  │ server  │  │ chronograph  │  │     bot      │         ││
│  │  │ :8787   │  │   :8000     │  │  (telegram)  │         ││
│  │  └────┬────┘  └──────┬──────┘  └──────────────┘         ││
│  │       │              │                                    ││
│  │       ▼              ▼                                    ││
│  │  /data/users/   /data/chronograph/                        ││
│  │  (named Docker volumes on persistent disk)                ││
│  └───────────────────────────────────────────────────────────┘│
│                                                                │
│  Cron: backup.sh → S3/R2 every 6 hours                        │
└──────────────────────────────────────────────────────────────┘
```

## Why Docker Compose (Not Kubernetes)

The spec's per-user SQLite model requires persistent disk. A VM has persistent disk. This eliminates the entire class of problems that K8s/ECS introduces (ephemeral containers, lost state, multi-replica write conflicts).

### Trade-off Comparison

| Concern | Single VM + Docker Compose | K8s / ECS |
|---------|---------------------------|-----------|
| Per-user SQLite | Works natively (persistent disk) | Broken without EFS/PVC + single-writer constraint |
| Horizontal scaling | Not possible (single machine) | Possible but requires Postgres migration |
| Deployment | `docker compose pull && up -d` | kubectl apply / ECS update-service |
| Cost | $9–43/month | $230–360/month |
| Operational complexity | Low (SSH + cron) | High (K8s cluster, Terraform modules, secret operators) |
| Dev-prod parity | Near-perfect (same compose file) | Poor (compose locally, K8s in prod) |

**When to upgrade:** When CPU on a single VM is sustained >80% (roughly 50-100 concurrent users), migrate SQLite → Postgres and move to a container orchestrator. Not before.

## Estimated Costs

| Provider | Spec | Monthly Cost |
|----------|------|-------------|
| Hetzner CX32 | 4 vCPU, 8GB RAM, 80GB disk | ~$9 |
| DigitalOcean Droplet | 4 vCPU, 8GB RAM, 80GB disk | ~$24 |
| AWS EC2 t3.medium | 2 vCPU, 4GB RAM + 100GB EBS | ~$43 |
| R2/S3 backup storage | 10-50GB | ~$0-5 |
| **Total** | | **$9–48/month** |

## Docker Compose Configuration

### Production (docker-compose.yaml)

```yaml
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

  server:
    image: ghcr.io/prem-ai/prem-server:${TAG:-latest}
    ports:
      - "127.0.0.1:8787:8787"
    env_file: .env.server
    environment:
      - CHRONOGRAPH_URL=http://chronograph:8000
    volumes:
      - server-data:/data
    depends_on:
      chronograph:
        condition: service_healthy
    restart: unless-stopped

  chronograph:
    image: ghcr.io/prem-ai/chronograph:${TAG:-latest}
    ports:
      - "127.0.0.1:8000:8000"
    env_file: .env.chronograph
    volumes:
      - cg-data:/data
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 10s
      retries: 5
    restart: unless-stopped

  bot:
    image: ghcr.io/prem-ai/prem-bot:${TAG:-latest}
    env_file: .env.bot
    environment:
      - AGENT_SERVER_URL=http://server:8787
    depends_on:
      server:
        condition: service_healthy
    restart: unless-stopped

volumes:
  caddy-data:
  server-data:
  cg-data:
```

### Local Development (docker-compose.override.yaml)

```yaml
services:
  caddy:
    profiles: ["production"]          # Skip Caddy in dev

  server:
    build:
      context: ../..
      dockerfile: apps/server/Dockerfile
    ports:
      - "8787:8787"                   # Expose directly
    volumes:
      - ../../apps/server/src:/repo/apps/server/src   # Hot reload
    environment:
      - STORAGE_ENDPOINT=http://minio:9000
      - STORAGE_ACCESS_KEY=minioadmin
      - STORAGE_SECRET_KEY=minioadmin

  chronograph:
    build:
      context: ../..
      dockerfile: infra/docker/Dockerfile.chronograph
    ports:
      - "8000:8000"

  bot:
    build:
      context: ../..
      dockerfile: apps/bot/Dockerfile

  minio:
    image: minio/minio
    command: server /data --console-address ":9001"
    ports:
      - "9000:9000"
      - "9001:9001"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    volumes:
      - minio-data:/data

volumes:
  minio-data:
```

## Environment Management

Three environments, one runtime model:

| | Local Dev | Prem Production | Enterprise VPC |
|---|-----------|----------------|----------------|
| **Runtime** | Docker Compose | Docker Compose | Docker Compose |
| **Compose files** | `docker-compose.yaml` + `override` | `docker-compose.yaml` only | `docker-compose.yaml` only |
| **TLS** | None (localhost) | Caddy + Let's Encrypt | Caddy + Let's Encrypt (or customer cert) |
| **File storage** | MinIO (local container) | Cloudflare R2 | S3 bucket (Terraform-created) |
| **KMS** | Local key file | Cloud KMS | Cloud KMS (Terraform-created) |
| **Provisioning** | `docker compose up` | Manual VM + `setup.sh` | `terraform apply` |
| **Deploys** | Rebuild locally | GitHub Actions → SSH | Customer pulls new images manually or via webhook |
| **Backups** | None | Cron → R2 | Cron → S3 (Terraform-created bucket) |
| **Cost** | $0 | $9–48/month | Customer's cloud bill ($30–60/month typical) |

## CI/CD Deployment

### Production Deploy (cd.yaml)

```yaml
deploy:
  needs: [build-server, build-bot, build-chronograph]
  if: always() && contains(needs.*.result, 'success')
  runs-on: ubuntu-latest
  steps:
    - uses: appleboy/ssh-action@v1
      with:
        host: ${{ secrets.SERVER_HOST }}
        username: deploy
        key: ${{ secrets.SSH_KEY }}
        script: |
          cd /opt/prem-app
          docker compose pull
          docker compose up -d --remove-orphans
          docker image prune -f
```

**No OIDC, no Terraform in CI, no kubectl.** Just pull images and restart containers.

## Health Checks

Every service exposes:
- `GET /health` — liveness (process alive)
- `GET /ready` — readiness (dependencies reachable)

Used by Docker Compose healthchecks and deploy verification.

---

*See [Infrastructure](../infrastructure/) for detailed infrastructure docs*  
*See [Operations](../operations/) for deployment procedures*
