# Deployment Procedures

**Purpose:** How to deploy Prem App to different environments

---

## Overview

Prem App uses a simple deployment model based on Docker Compose. There are three deployment paths:

1. **Local Development** - Docker Compose with hot reload
2. **Prem Production** - GitHub Actions → SSH → Docker Compose
3. **Enterprise VPC** - Terraform → cloud-init → Docker Compose

## Deployment Paths

### 1. Local Development

**Purpose:** Local development and testing

**Command:**
```bash
# Start all services
docker compose -f infra/docker/docker-compose.override.yaml up

# Or with pnpm
pnpm dev:services
```

**Characteristics:**
- Hot reload enabled
- MinIO for local S3
- No TLS
- Direct port access

---

### 2. Prem Production

**Purpose:** Deploy to Prem's managed infrastructure

**Trigger:** Push to `main` branch

**Pipeline:**
```
GitHub Actions (cd.yaml)
├── Build Docker images
│   ├── server
│   ├── bot
│   └── chronograph
├── Push to GHCR
└── Deploy via SSH
    ├── SSH into server
    ├── docker compose pull
    └── docker compose up -d
```

**Workflow:**

```yaml
# .github/workflows/cd.yaml
name: CD

on:
  push:
    branches: [main]

jobs:
  build-server:
    if: contains(github.event.head_commit.modified, 'apps/server/')
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Build and push
        uses: docker/build-push-action@v5
        with:
          context: .
          file: apps/server/Dockerfile
          push: true
          tags: ghcr.io/prem-ai/prem-server:${{ github.sha }}
  
  build-bot:
    if: contains(github.event.head_commit.modified, 'apps/bot/')
    # ... similar
  
  build-chronograph:
    if: contains(github.event.head_commit.modified, 'apps/chronograph/')
    # ... similar
  
  deploy:
    needs: [build-server, build-bot, build-chronograph]
    if: always() && contains(needs.*.result, 'success')
    runs-on: ubuntu-latest
    steps:
      - name: Deploy to server
        uses: appleboy/ssh-action@v1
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

**Manual Deploy:**
```bash
# If needed, deploy manually
ssh deploy@your-server
cd /opt/prem-app
docker compose pull
docker compose up -d
```

---

### 3. Enterprise VPC

**Purpose:** One-click deployment for enterprise customers

**Prerequisites:**
- AWS CLI configured
- Domain DNS configured
- Terraform installed

**Steps:**
```bash
cd infra/terraform/aws

# Copy and edit variables
cp terraform.tfvars.example terraform.tfvars
# Edit with customer values

# Deploy
terraform init
terraform apply

# Output:
# - app_url: https://customer-domain.com
# - ssh_command: ssh command for access
# - backup_bucket: S3 bucket name
```

**What Happens:**
1. Terraform creates VPC, EC2, S3, KMS
2. cloud-init runs on VM boot:
   - Installs Docker
   - Pulls images from GHCR
   - Writes `.env` files
   - Starts Docker Compose
   - Configures Caddy
   - Sets up backup cron

---

## Deployment Checklist

### Before Deploy

- [ ] Tests pass (`pnpm test`)
- [ ] Type check passes (`pnpm typecheck`)
- [ ] Docker images build locally
- [ ] Environment variables updated
- [ ] Database migrations planned (if any)
- [ ] Backup current data

### During Deploy

- [ ] Monitor health endpoints
- [ ] Check logs for errors
- [ ] Verify all services start
- [ ] Test critical user flows

### After Deploy

- [ ] Verify /health returns 200
- [ ] Verify /ready returns 200
- [ ] Check error rates
- [ ] Monitor for 30 minutes
- [ ] Update deployment log

## Rollback Procedure

### Quick Rollback (Docker Compose)

```bash
# On server
ssh deploy@your-server
cd /opt/prem-app

# List available images
docker images | grep prem

# Rollback to previous image
docker compose down
docker compose up -d --no-deps --build server

# Or use specific tag
export TAG=previous-version
docker compose pull
docker compose up -d
```

### Full Rollback (Terraform)

```bash
# If Terraform deployment failed
terraform destroy

# Fix issues
# ...

# Redeploy
terraform apply
```

## Environment Variables

### Production .env.server

```bash
# Copy from template
cp .env.server.sample .env.server

# Edit with production values
nano .env.server

# Required:
# - ANTHROPIC_API_KEY
# - SUPABASE_URL
# - SUPABASE_ANON_KEY
# - STORAGE_ENDPOINT
# - STORAGE_ACCESS_KEY
# - STORAGE_SECRET_KEY
# - KMS_KEY_ID (for OAuth encryption)
```

## Blue-Green Deployment (Future)

For zero-downtime deployments:

```bash
# Not implemented in V1
# Would require:
# - Load balancer
# - Two VM instances
# - Database migration strategy
```

## Deployment Verification

### Health Checks

```bash
# Check all services
curl https://api.prem.app/health
curl https://api.prem.app/ready

# Check individual services
docker compose ps
docker compose logs server --tail 100
```

### Smoke Tests

```bash
# Test authentication
curl -X POST https://api.prem.app/auth/exchange \
  -H "Content-Type: application/json" \
  -d '{"code": "test"}'

# Test agent chat
curl -X POST https://api.prem.app/agent/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello"}'
```

## Deployment Log

Keep a log of all deployments:

```markdown
## Deployment Log

### 2026-02-07 - v1.0.0
- **Deployed by:** @devops
- **Commit:** abc123
- **Changes:** Initial release
- **Status:** Success
- **Notes:** -

### 2026-02-08 - v1.0.1
- **Deployed by:** @devops
- **Commit:** def456
- **Changes:** Bug fix for file upload
- **Status:** Success
- **Notes:** -
```

---

*See [Operations Overview](../README.md) for operational context*  
*See [Troubleshooting](./troubleshooting.md) for issue resolution*
