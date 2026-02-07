# Runbook

## Common Issues

### Deployment Fails

**Symptom:** `terraform apply` fails

**Check:**
- AWS credentials configured?
- S3 bucket name unique?
- Region has required instance types?

**Fix:**
```bash
aws configure
# Update bucket name in terraform.tfvars
terraform apply
```

### App Not Responding

**Symptom:** Can't reach app URL

**Check:**
- EC2 instance running?
- Docker containers running?
- Caddy configured correctly?

**Fix:**
```bash
ssh -i key.pem ubuntu@<ip>
docker ps
docker logs prem-app
docker logs caddy
```

### Backup Failures

**Symptom:** Backups not appearing in S3

**Check:**
- Cron job configured?
- IAM permissions correct?
- S3 bucket exists?

**Fix:**
```bash
# Check cron
sudo crontab -l

# Test backup manually
sudo /opt/prem-app/backup.sh
```

## Maintenance Tasks

### Rotate Credentials

1. Update in AWS Secrets Manager
2. Restart containers:
   ```bash
   docker compose restart
   ```

### Scale Up

1. Edit `terraform.tfvars`:
   ```
   instance_type = "t3.large"
   ```
2. Apply:
   ```bash
   terraform apply
   ```

### Restore from Backup

1. List backups:
   ```bash
   aws s3 ls s3://<bucket>/backups/
   ```
2. Download and restore:
   ```bash
   aws s3 cp s3://<bucket>/backups/<file> .
   tar -xzf <file> -C /data
   ```

## Emergency Contacts

- **On-call:** [TBD]
- **Slack:** [TBD]

---

*See [deployment.md](./deployment.md) for deployment instructions*
