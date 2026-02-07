# Infrastructure

**Purpose:** Deployment, storage, and operational infrastructure

---

## Overview

The infrastructure layer provides the runtime environment for Prem App V1. It uses Docker Compose as the universal runtime across all environments (local dev, Prem-hosted, enterprise VPCs) with Terraform for one-click enterprise provisioning.

## Key Principles

1. **Docker Compose Everywhere** - Same runtime in dev, staging, and production
2. **Terraform for Enterprise Only** - One-click customer provisioning, not for Prem's own infra
3. **VM-Based** - Persistent disk required for SQLite, no Kubernetes for V1
4. **S3-Compatible Storage** - Works with R2, S3, GCS, MinIO

## Documentation Sections

### [Docker Compose](./docker-compose.md)
- Production and local development configurations
- Service definitions and dependencies
- Volume management

### [Terraform](./terraform.md)
- One-click AWS/GCP/Azure provisioning
- Enterprise VPC deployment
- Customer experience

### [Storage](./storage.md)
- S3-compatible object storage
- SQLite backup strategy
- Retention policies

### [Secrets](./secrets.md)
- KMS integration
- Environment variable management
- OAuth token encryption

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Infrastructure Stack                                        │
│                                                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  Docker Compose (Universal Runtime)                   │  │
│  │  ┌─────────┐ ┌───────────┐ ┌─────────┐ ┌──────────┐  │  │
│  │  │  Caddy  │ │  Server   │ │   Bot   │ │Chronograph│  │  │
│  │  │ (TLS)   │ │ (Mastra)  │ │(Telegram│ │ (Python)  │  │  │
│  │  └────┬────┘ └─────┬─────┘ └────┬────┘ └────┬─────┘  │  │
│  │       └─────────────┴────────────┴───────────┘        │  │
│  │                      │                                │  │
│  │                      ▼                                │  │
│  │  ┌───────────────────────────────────────────────┐   │  │
│  │  │  Named Volumes (Persistent Disk)              │   │  │
│  │  │  /data/users/{user_id}/                       │   │  │
│  │  │  /data/chronograph/                           │   │  │
│  │  └───────────────────────────────────────────────┘   │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  Terraform (Enterprise Provisioning)                  │  │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌──────────┐   │  │
│  │  │   VPC   │ │   EC2   │ │   S3    │ │   KMS    │   │  │
│  │  │Network  │ │   VM    │ │ Backup  │ │  Keys    │   │  │
│  │  └─────────┘ └─────────┘ └─────────┘ └──────────┘   │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  Backup Automation (Cron)                             │  │
│  │  SQLite .backup → rclone → S3/R2 every 6 hours       │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Environments

| Environment | Runtime | Provisioning | TLS | Storage |
|-------------|---------|--------------|-----|---------|
| **Local Dev** | Docker Compose + override | Manual | None | MinIO |
| **Prem Production** | Docker Compose | Manual VM + setup.sh | Caddy + Let's Encrypt | Cloudflare R2 |
| **Enterprise VPC** | Docker Compose | Terraform | Caddy + Let's Encrypt | Customer S3 |

## Cost Estimates

| Provider | Spec | Monthly Cost |
|----------|------|-------------|
| Hetzner CX32 | 4 vCPU, 8GB RAM, 80GB disk | ~$9 |
| DigitalOcean Droplet | 4 vCPU, 8GB RAM, 80GB disk | ~$24 |
| AWS EC2 t3.medium | 2 vCPU, 4GB RAM + 100GB EBS | ~$43 |
| R2/S3 backup storage | 10-50GB | ~$0-5 |
| **Total** | | **$9–48/month** |

## Directory Structure

```
infra/
├── docker/
│   ├── docker-compose.yaml         # Production compose
│   ├── docker-compose.override.yaml # Local dev additions
│   ├── Caddyfile                   # Reverse proxy config
│   └── backup.sh                   # Backup automation script
├── deploy/
│   ├── setup.sh                    # One-time VM setup
│   └── deploy.sh                   # Pull images + restart
└── terraform/
    ├── aws/                        # AWS one-click module
    │   ├── main.tf
    │   ├── variables.tf
    │   ├── outputs.tf
    │   ├── cloud-init.yaml.tpl
    │   └── terraform.tfvars.example
    ├── gcp/                        # GCP module (future)
    └── azure/                      # Azure module (future)
```

## Quick Start

### Local Development

```bash
# Start all services
docker compose -f infra/docker/docker-compose.override.yaml up

# Or with pnpm
pnpm dev:services
```

### Enterprise Deployment

```bash
cd infra/terraform/aws
cp terraform.tfvars.example terraform.tfvars
# Edit with your values
terraform init
terraform apply
# Output: app_url, ssh_command, backup_bucket
```

---

*See [Docker Compose](./docker-compose.md) for service configuration*  
*See [Terraform](./terraform.md) for enterprise provisioning*  
*See [Storage](./storage.md) for backup strategy*  
*See [Secrets](./secrets.md) for security configuration*
