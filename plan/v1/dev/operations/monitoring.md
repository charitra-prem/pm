# Operations - Monitoring

**Purpose:** Health checks, metrics, and alerting

---

## Overview

Monitoring is essential for maintaining system reliability. Prem App V1 includes basic monitoring through health endpoints, logs, and optional external monitoring tools.

## Health Endpoints

### Liveness Check

```http
GET /health

Response:
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2026-02-07T12:00:00Z"
}
```

**Purpose:** Verify the server process is running.

**Used by:**
- Docker Compose healthcheck
- Load balancers (if applicable)
- Kubernetes liveness probe (future)

### Readiness Check

```http
GET /ready

Response:
{
  "status": "ready",
  "dependencies": {
    "chronograph": "healthy",
    "storage": "healthy"
  }
}
```

**Purpose:** Verify all dependencies are reachable.

**Used by:**
- Deployment verification
- Service mesh health checks

## Docker Compose Health Checks

```yaml
# infra/docker/docker-compose.yaml
services:
  server:
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8787/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
    
  chronograph:
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 10s
      timeout: 5s
      retries: 5
```

## Logging

### Structured Logging

```typescript
// src/lib/logger.ts
import pino from 'pino';

export const logger = pino({
  level: process.env.LOG_LEVEL || 'info',
  formatters: {
    level: (label) => ({ level: label }),
  },
  base: {
    service: 'prem-server',
    version: process.env.VERSION || 'unknown',
  },
});

// Usage
logger.info({ userId: '123', action: 'file_upload' }, 'File uploaded');
logger.error({ error: err.message, stack: err.stack }, 'Upload failed');
```

### Log Output

```json
{
  "level": "info",
  "time": 1707312000000,
  "pid": 1234,
  "hostname": "prem-server",
  "service": "prem-server",
  "version": "1.0.0",
  "userId": "123",
  "action": "file_upload",
  "msg": "File uploaded"
}
```

### Viewing Logs

```bash
# All services
docker compose logs -f

# Specific service
docker compose logs -f server

# Last 100 lines
docker compose logs --tail 100 server

# Since specific time
docker compose logs --since 2026-02-07T12:00:00 server
```

## Metrics

### Basic Metrics

Track these key metrics:

| Metric | How to Track | Alert Threshold |
|--------|--------------|-----------------|
| **Uptime** | Health endpoint | < 99.9% |
| **Response Time** | Application logs | > 2s p95 |
| **Error Rate** | Application logs | > 1% |
| **CPU Usage** | `docker stats` | > 80% |
| **Memory Usage** | `docker stats` | > 80% |
| **Disk Usage** | `df -h` | > 80% |
| **Active Users** | Application logs | N/A |

### Collecting Metrics

```bash
# CPU/Memory
docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}"

# Disk usage
df -h /data

# Request count (from logs)
docker compose logs server | grep "GET\|POST" | wc -l

# Error count
docker compose logs server | grep "ERROR" | wc -l
```

## External Monitoring (Optional)

### Uptime Kuma

Self-hosted uptime monitoring:

```yaml
# Add to docker-compose.yaml (optional)
services:
  uptime-kuma:
    image: louislam/uptime-kuma:1
    ports:
      - "3001:3001"
    volumes:
      - uptime-kuma-data:/app/data
    restart: unless-stopped
```

**Features:**
- HTTP(s) monitoring
- Certificate expiry alerts
- Notifications (email, Slack, etc.)

### CloudWatch (AWS)

For AWS deployments:

```bash
# Install CloudWatch agent
sudo yum install amazon-cloudwatch-agent

# Configure
sudo /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-config-wizard

# Start
sudo systemctl start amazon-cloudwatch-agent
```

**Metrics to send:**
- CPU utilization
- Memory usage
- Disk usage
- Custom application metrics

## Alerting

### Basic Alerts

Set up alerts for critical conditions:

| Condition | Severity | Action |
|-----------|----------|--------|
| Service down | Critical | Page on-call |
| High CPU >80% | Warning | Investigate |
| Disk full >90% | Critical | Free space |
| Backup failed | Warning | Retry + notify |
| Error rate >5% | Critical | Investigate |

### Alert Implementation

**Simple script:**
```bash
#!/bin/bash
# /opt/prem-app/alert.sh

URL="https://api.prem.app/health"
WEBHOOK="https://hooks.slack.com/services/..."

if ! curl -sf "$URL" > /dev/null; then
  curl -X POST -H 'Content-type: application/json' \
    --data '{"text":"Prem App is down!"}' \
    "$WEBHOOK"
fi
```

**Cron:**
```bash
# Check every minute
* * * * * /opt/prem-app/alert.sh
```

## Log Aggregation (Future)

For production with multiple instances:

### Loki + Grafana

```yaml
# Add to docker-compose.yaml (future)
services:
  loki:
    image: grafana/loki:2.9.0
    ports:
      - "3100:3100"
    volumes:
      - ./loki-config.yaml:/etc/loki/local-config.yaml
    
  promtail:
    image: grafana/promtail:2.9.0
    volumes:
      - /var/log:/var/log:ro
      - ./promtail-config.yaml:/etc/promtail/config.yml
    
  grafana:
    image: grafana/grafana:latest
    ports:
      - "3000:3000"
```

## Monitoring Checklist

### Daily

- [ ] Check health endpoints
- [ ] Review error logs
- [ ] Verify backups completed

### Weekly

- [ ] Review resource usage trends
- [ ] Check disk space growth
- [ ] Analyze error patterns

### Monthly

- [ ] Capacity planning review
- [ ] Alert threshold tuning
- [ ] Log retention verification

## Troubleshooting Monitoring Issues

### Health Check Failing

```bash
# Check if service is running
docker compose ps

# Check logs
docker compose logs server

# Test manually
curl http://localhost:8787/health
```

### High Resource Usage

```bash
# Find culprit process
docker stats

# Check for memory leaks
docker compose logs server | grep -i "memory\|heap"

# Restart service
docker compose restart server
```

### Missing Logs

```bash
# Check log driver
docker inspect prem-app-server | grep -A 5 LogConfig

# Check disk space for logs
df -h /var/lib/docker

# Rotate logs
docker system prune
```

---

*See [Operations Overview](../README.md) for operational context*  
*See [Troubleshooting](./troubleshooting.md) for issue resolution*
