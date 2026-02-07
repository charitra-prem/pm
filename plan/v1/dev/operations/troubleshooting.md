# Troubleshooting Guide

**Purpose:** Common issues and their solutions

---

## Quick Diagnostics

### Check Service Health

```bash
# All services
docker compose ps

# Specific service logs
docker compose logs server --tail 100 -f
docker compose logs chronograph --tail 50
docker compose logs bot --tail 50

# Health endpoints
curl http://localhost:8787/health
curl http://localhost:8787/ready
curl http://localhost:8000/health
```

### Check System Resources

```bash
# Disk usage
df -h

# Memory usage
free -h

# CPU usage
top

# Docker stats
docker stats
```

## Common Issues

### 1. Service Won't Start

**Symptom:** Container exits immediately

**Check:**
```bash
# View logs
docker compose logs server

# Check for errors:
# - Missing environment variables
# - Database connection failed
# - Port already in use
```

**Fix:**
```bash
# Missing env var
# Edit .env.server and restart
docker compose restart server

# Port conflict
# Check what's using the port
lsof -i :8787
# Kill process or change port

# Database issue
# Check SQLite permissions
ls -la /data/users/
```

### 2. Cannot Connect to Server

**Symptom:** Connection refused or timeout

**Check:**
```bash
# Is server running?
docker compose ps

# Is it listening?
netstat -tlnp | grep 8787

# Firewall/security group?
# Check AWS security group allows 443
```

**Fix:**
```bash
# Restart server
docker compose restart server

# Check Caddy
docker compose logs caddy
docker compose restart caddy

# Verify DNS
nslookup api.prem.app
```

### 3. High Memory Usage

**Symptom:** OOM errors, slow performance

**Check:**
```bash
# Memory usage by container
docker stats --no-stream

# Top processes in container
docker compose exec server ps aux --sort=-%mem
```

**Fix:**
```bash
# Restart service
docker compose restart server

# Scale up VM (Terraform)
# Edit terraform.tfvars:
# instance_type = "t3.large"
terraform apply

# Add swap (temporary fix)
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### 4. Disk Full

**Symptom:** Cannot write files, SQLite errors

**Check:**
```bash
# Disk usage
df -h

# Large files
sudo du -sh /data/* | sort -hr
sudo du -sh /var/lib/docker/* | sort -hr
```

**Fix:**
```bash
# Clean up Docker
docker system prune -a

# Clean old backups
# (keeps last 30 days automatically)

# Expand volume (AWS)
# 1. Increase volume size in AWS console
# 2. Resize filesystem
sudo growpart /dev/nvme0n0 1
sudo resize2fs /dev/nvme0n01
```

### 5. Backup Failures

**Symptom:** No new backups in S3/R2

**Check:**
```bash
# Check cron
crontab -l

# Check backup script
sudo /opt/prem-app/backup.sh

# Check rclone config
rclone listremotes
rclone ls remote:prem-backups/
```

**Fix:**
```bash
# Test backup manually
sudo /opt/prem-app/backup.sh

# Check S3 credentials
cat /opt/prem-app/.env.server | grep STORAGE

# Reconfigure rclone
rclone config
```

### 6. Authentication Issues

**Symptom:** 401 errors, cannot login

**Check:**
```bash
# Check Supabase status
curl $SUPABASE_URL/health

# Check JWT validation
docker compose logs server | grep "auth"

# Check token expiration
```

**Fix:**
```bash
# Restart server
docker compose restart server

# Check environment variables
docker compose exec server env | grep SUPABASE

# Regenerate tokens (if needed)
# Via Supabase dashboard
```

### 7. Sandbox Execution Fails

**Symptom:** Agent cannot execute commands

**Check:**
```bash
# Check bwrap installed
docker compose exec server which bwrap

# Check permissions
docker compose exec server ls -la /usr/bin/bwrap

# Check sandbox logs
docker compose logs server | grep "sandbox"
```

**Fix:**
```bash
# bwrap not found
# Install in Dockerfile

# Permission denied
# Check apparmor/selinux
sudo aa-status

# Resource limits
# Check systemd-run availability
docker compose exec server which systemd-run
```

### 8. Database Corruption

**Symptom:** SQLite errors, data inconsistencies

**Check:**
```bash
# Check database integrity
docker compose exec server sqlite3 /data/users/{user_id}/memory.db "PRAGMA integrity_check;"

# Check for errors
docker compose logs server | grep -i "sqlite\|database"
```

**Fix:**
```bash
# Restore from backup
# See storage.md for restore procedure

# If minor corruption
sqlite3 /data/users/{user_id}/memory.db ".recover" | sqlite3 /data/users/{user_id}/memory.db.recovered
```

### 9. Slow Performance

**Symptom:** High latency, timeouts

**Check:**
```bash
# Response times
curl -w "@curl-format.txt" -o /dev/null -s http://localhost:8787/health

# Database performance
docker compose exec server sqlite3 /data/users/{user_id}/memory.db "PRAGMA optimize;"

# Resource usage
docker stats --no-stream
```

**Fix:**
```bash
# Optimize SQLite
docker compose exec server sqlite3 /data/users/{user_id}/memory.db "VACUUM;"

# Scale up VM
# Edit terraform.tfvars and apply

# Check for N+1 queries
# Review application logs
```

### 10. Telegram Bot Not Responding

**Symptom:** No response to messages

**Check:**
```bash
# Check bot logs
docker compose logs bot

# Check webhook status
# (if using webhooks)
curl https://api.telegram.org/bot$TOKEN/getWebhookInfo

# Check bot token
docker compose exec bot env | grep TELEGRAM
```

**Fix:**
```bash
# Restart bot
docker compose restart bot

# Reset webhook (if needed)
curl -X POST "https://api.telegram.org/bot$TOKEN/deleteWebhook"

# Verify token with BotFather
```

## Debug Mode

### Enable Debug Logging

```bash
# Edit .env.server
DEBUG=true
LOG_LEVEL=debug

# Restart
docker compose restart server
```

### Access Container Shell

```bash
# Server
docker compose exec server sh

# Database access
docker compose exec server sqlite3 /data/users/{user_id}/memory.db

# Check files
docker compose exec server ls -la /data/users/{user_id}/files/
```

### Network Debugging

```bash
# Test connectivity
docker compose exec server curl http://chronograph:8000/health

# Check DNS
docker compose exec server nslookup api.prem.app

# Trace route
docker compose exec server traceroute 8.8.8.8
```

## Getting Help

### Information to Collect

When reporting an issue, include:

1. **Error messages** (full logs)
2. **Steps to reproduce**
3. **Environment details:**
   - Deployment type (local/Prem/enterprise)
   - Version/commit hash
   - VM specs
4. **Recent changes**
5. **Impact** (number of users affected)

### Escalation Path

1. **Check documentation** (this guide)
2. **Search logs** for error patterns
3. **Try fixes** from this guide
4. **File issue** with collected information
5. **Escalate** if critical (outage, data loss)

---

*See [Operations Overview](../README.md) for operational context*  
*See [Runbook](./runbook.md) for emergency procedures*
