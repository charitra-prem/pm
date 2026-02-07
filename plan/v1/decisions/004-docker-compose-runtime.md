# ADR 004: Docker Compose as Universal Runtime

## Status
Accepted

## Context

We need a deployment runtime that works consistently across:
- Local development (developer laptops)
- Prem's managed production servers
- Enterprise customer VPCs

Requirements:
- Same runtime everywhere (dev-prod parity)
- Simple to understand and debug
- No complex orchestration for V1
- Persistent disk for SQLite
- Cost-effective

Considered options:
- **Docker Compose** - Simple, same file everywhere, persistent disk
- **Kubernetes** - Industry standard, but complex and expensive for V1
- **ECS/Fargate** - AWS-specific, ephemeral storage (bad for SQLite)
- **Nomad** - Good middle ground, but adds complexity

## Decision

Use Docker Compose as the universal runtime for all environments.

## Consequences

**Pros:**
- Near-perfect dev-prod parity
- Simple to understand (single YAML file)
- Persistent disk works natively
- Low cost ($9-43/month vs $230-360 for K8s)
- Easy to debug (SSH + docker logs)
- Works with Terraform for enterprise

**Cons:**
- No horizontal scaling (single VM)
- Manual deployment process
- No built-in service discovery
- Not "cloud-native"

**Mitigations:**
- Vertical scaling for V1 (larger VMs)
- GitHub Actions for automated deploys
- Docker Compose service names for discovery
- Terraform for infrastructure, Compose for runtime

## Notes

- Same `docker-compose.yaml` in all environments
- Override file for local dev additions
- Caddy handles TLS in production
- Upgrade path: migrate SQLite → Postgres, then add K8s

## Related

- [Deployment Model](../../dev/architecture/deployment-model.md)
- [Infrastructure Overview](../../dev/infrastructure/)
