# Operations

**Purpose:** Running and maintaining Prem App in production

---

## Overview

This section covers the operational aspects of running Prem App V1 in production, including deployment procedures, monitoring, troubleshooting, and emergency response.

## Documentation Sections

### [Deployment](./deployment.md)
- Deploy procedures for different environments
- CI/CD pipeline
- Rollback procedures

### [Monitoring](./monitoring.md)
- Health checks and metrics
- Log aggregation
- Alerting

### [Troubleshooting](./troubleshooting.md)
- Common issues and solutions
- Debug procedures
- Diagnostic commands

### [Runbook](./runbook.md)
- Emergency procedures
- Incident response
- Recovery procedures

## Operational Principles

1. **Simplicity** - Docker Compose everywhere, no complex orchestration
2. **Observability** - Health endpoints, structured logging
3. **Recoverability** - Automated backups, documented restore procedures
4. **Security** - Regular secret rotation, minimal attack surface

## Environments

| Environment | Managed By | Access |
|-------------|-----------|--------|
| **Local Dev** | Developer | Full access |
| **Prem Production** | Prem team | SSH + logs |
| **Enterprise VPC** | Customer | Customer-managed |

## Support Model

**Prem-hosted:**
- Prem team manages infrastructure
- Customers file tickets
- Prem handles deployments

**Enterprise self-hosted:**
- Customer manages infrastructure
- Documentation and runbooks provided
- Customer handles deployments
- Escalation to Prem for issues

---

*See [Infrastructure](../infrastructure/) for infrastructure setup*  
*See [Architecture](../../architecture/) for system design*
