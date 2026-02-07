# ADR 002: AWS as Primary Cloud Provider

## Status
Accepted

## Context
Need to choose primary cloud provider for v1 deployment. Requirements:
- One-click deployment via Terraform
- Cost-effective for small-to-medium deployments
- Good managed service ecosystem

Considered options:
- **AWS** - Most mature, broad service offering, good Terraform support
- **GCP** - Good for AI/ML workloads, newer services
- **Azure** - Enterprise-friendly, good Windows integration

## Decision
Use AWS as primary cloud provider for v1.

## Consequences

**Pros:**
- Broadest service ecosystem
- Excellent Terraform provider
- Most documentation/examples
- Customers already familiar

**Cons:**
- Complex pricing
- Can be overwhelming
- Not always cheapest

## Notes
Will add GCP and Azure support in v2.
