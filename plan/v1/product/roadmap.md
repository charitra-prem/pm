# Roadmap

**Status:** Active Development | **Last Updated:** 2026-02-07

---

## Phase 1: MVP (Current)

**Goal:** Core platform with basic agent capabilities

**Timeline:** Q1 2026

### Sprint 1: Foundation
- [ ] Root workspace configuration (pnpm-workspace.yaml, turbo.json, .gitmodules)
- [ ] packages/contracts - Zod schemas for tasks/settings/auth
- [ ] apps/server scaffold - Mastra agent backend
- [ ] Docker Compose setup - local development

### Sprint 2: Desktop Integration
- [ ] Desktop SDK integration (@kortix/react-sdk)
- [ ] KortixProvider + MastraAdapter wiring
- [ ] Server URL resolution (build-time + runtime override)
- [ ] OAuth flow implementation (local callback server)
- [ ] Thin API wrappers for tasks/settings

### Sprint 3: Bot & Infrastructure
- [ ] apps/bot scaffold - Telegram bot
- [ ] Bot relay to agent server
- [ ] Dockerfiles for all services
- [ ] CI/CD workflows (ci.yaml, cd.yaml)

### Sprint 4: Deployment & Security
- [ ] AWS Terraform module
- [ ] Backup automation
- [ ] Security hardening
- [ ] Documentation completion

**Deliverables:**
- Working desktop client (Mac)
- Agent server with file operations
- Telegram bot
- AWS one-click deployment
- Basic connectors (Gmail, Slack)

**Milestone:** Private beta with 5-10 users

---

## Phase 2: Expansion

**Goal:** More integrations and improved security

**Timeline:** Q2 2026

### Key Deliverables
- [ ] Slack integration (bot)
- [ ] WhatsApp integration (bot)
- [ ] Enhanced sandboxing (gVisor/Firecracker)
- [ ] GCP deployment option
- [ ] Background job scheduling (Chronograph full integration)
- [ ] Advanced monitoring and alerting
- [ ] Windows desktop client (beta)

**Milestone:** Public launch

---

## Phase 3: Scale

**Goal:** Enterprise features and multi-cloud

**Timeline:** Q3-Q4 2026

### Key Deliverables
- [ ] Azure deployment
- [ ] Enterprise SSO (SAML/OIDC)
- [ ] Audit logging
- [ ] Advanced monitoring (Loki, Grafana)
- [ ] Plugin system for custom agents
- [ ] Linux desktop client
- [ ] Kubernetes deployment option
- [ ] Postgres migration for horizontal scaling

**Milestone:** Enterprise customers

---

## Current Sprint Details

### Sprint 1: Foundation

**Dates:** Not scheduled yet

**Goals:**
1. Set up monorepo workspace structure
2. Create shared contracts package
3. Scaffold Mastra agent backend
4. Set up local development environment

**Tasks:**
- Update pnpm-workspace.yaml with new apps
- Configure turbo.json with new tasks
- Add .gitmodules for Chronograph
- Create packages/contracts with Zod schemas
- Scaffold apps/server with Hono + Mastra
- Set up Docker Compose for local dev
- Create Dockerfiles with multi-stage builds

**Dependencies:**
- Access to premAI-io/prem-agents repo
- Access to premAI-io/chronograph repo
- Kortix SDK access

**Success Criteria:**
- `pnpm install` resolves all packages
- `docker compose up` starts full stack
- `pnpm dev:server` responds to GET /health
- CI passes on PR

---

## Scaling Path

| Signal | Action |
|--------|--------|
| Single VM CPU sustained >80% | Vertical scale (larger instance) |
| >50 concurrent users | Migrate SQLite → Postgres |
| Need horizontal scaling | Add ALB + multiple instances |
| Enterprise requires K8s | Add infra/k8s/ deployment option |
| Multi-region requirement | Add read replicas + CDN |

---

## Risk Factors

**Technical Risks:**
- Mastra framework maturity
- Sandboxing complexity
- Cross-platform desktop challenges

**Business Risks:**
- Market timing
- Competition
- Enterprise sales cycle

**Mitigation:**
- Early beta testing
- Strong documentation
- Focus on security differentiation

---

*See [Features](./features.md) for detailed specifications*  
*See [User Stories](./user-stories.md) for requirements*
