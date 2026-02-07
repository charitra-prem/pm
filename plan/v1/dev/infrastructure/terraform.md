# Terraform - Enterprise One-Click Provisioning

**Purpose:** One-click deployment for enterprise customers

---

## Overview

Terraform exists solely for enterprise customers to provision the full Prem App stack in their own cloud account with a single command. It is **NOT** used for Prem's own infrastructure.

**Customer Experience:**
```bash
git clone https://github.com/premAI-io/prem-app
cd infra/terraform/aws
cp terraform.tfvars.example terraform.tfvars
# Edit: region, domain, API keys, VPC settings
terraform init
terraform apply
# → Output: app_url, ssh_command, backup_bucket
```

## Design Principles

1. **One module per cloud** - Not shared abstractions (each cloud is different enough)
2. **Flat main.tf** - ~100-150 lines, easy to audit and debug
3. **cloud-init does the work** - Terraform provisions VM; cloud-init installs/configures
4. **Existing VPC support** - Enterprise customers usually have VPCs already
5. **No state server required** - Customer manages state locally or in their S3

## AWS Module

### What Gets Created

1. **Networking**
   - VPC + public subnet (or use existing `vpc_id` + `subnet_id`)
   - Security group (443 inbound, all outbound)

2. **Compute**
   - EC2 instance (t3.medium or larger)
   - EBS data volume mounted at `/data`

3. **Storage**
   - S3 bucket for backups with lifecycle rules

4. **Secrets**
   - KMS key for OAuth token encryption

5. **Bootstrap**
   - cloud-init installs Docker, pulls images, writes `.env` files, starts Compose

### File Structure

```
infra/terraform/aws/
├── main.tf                    # All resources (~150 lines)
├── variables.tf               # Customer inputs
├── outputs.tf                 # App URL, SSH command, etc.
├── cloud-init.yaml.tpl        # VM bootstrap template
└── terraform.tfvars.example   # Documented template
```

### main.tf

```hcl
# infra/terraform/aws/main.tf

terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

# VPC (create or use existing)
resource "aws_vpc" "prem" {
  count = var.vpc_id == "" ? 1 : 0
  
  cidr_block           = "10.0.0.0/16"
  enable_dns_hostnames = true
  enable_dns_support   = true
  
  tags = {
    Name = "prem-app-vpc"
  }
}

resource "aws_subnet" "prem" {
  count = var.subnet_id == "" ? 1 : 0
  
  vpc_id                  = var.vpc_id == "" ? aws_vpc.prem[0].id : var.vpc_id
  cidr_block              = "10.0.1.0/24"
  availability_zone       = "${var.region}a"
  map_public_ip_on_launch = true
  
  tags = {
    Name = "prem-app-subnet"
  }
}

resource "aws_internet_gateway" "prem" {
  count = var.vpc_id == "" ? 1 : 0
  vpc_id = aws_vpc.prem[0].id
  
  tags = {
    Name = "prem-app-igw"
  }
}

resource "aws_route_table" "prem" {
  count = var.vpc_id == "" ? 1 : 0
  vpc_id = aws_vpc.prem[0].id
  
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.prem[0].id
  }
  
  tags = {
    Name = "prem-app-rt"
  }
}

resource "aws_route_table_association" "prem" {
  count = var.vpc_id == "" ? 1 : 0
  subnet_id      = aws_subnet.prem[0].id
  route_table_id = aws_route_table.prem[0].id
}

# Security Group
resource "aws_security_group" "prem" {
  name_prefix = "prem-app-"
  vpc_id      = var.vpc_id == "" ? aws_vpc.prem[0].id : var.vpc_id
  
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  
  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  
  dynamic "ingress" {
    for_each = var.ssh_allowed_cidrs
    content {
      from_port   = 22
      to_port     = 22
      protocol    = "tcp"
      cidr_blocks = [ingress.value]
    }
  }
  
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  
  tags = {
    Name = "prem-app-sg"
  }
}

# EC2 Instance
resource "aws_instance" "prem" {
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id == "" ? aws_subnet.prem[0].id : var.subnet_id
  vpc_security_group_ids = [aws_security_group.prem.id]
  key_name               = var.ssh_key_name
  
  root_block_device {
    volume_size = 20
    volume_type = "gp3"
  }
  
  user_data = templatefile("${path.module}/cloud-init.yaml.tpl", {
    domain              = var.domain
    anthropic_api_key   = var.anthropic_api_key
    google_client_id    = var.google_client_id
    google_client_secret = var.google_client_secret
    supabase_url        = var.supabase_url
    supabase_anon_key   = var.supabase_anon_key
    telegram_bot_token  = var.telegram_bot_token
    image_tag           = var.image_tag
  })
  
  tags = {
    Name = "prem-app-server"
  }
}

# EBS Data Volume
resource "aws_ebs_volume" "prem_data" {
  availability_zone = aws_instance.prem.availability_zone
  size              = var.volume_size_gb
  type              = "gp3"
  
  tags = {
    Name = "prem-app-data"
  }
}

resource "aws_volume_attachment" "prem_data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.prem_data.id
  instance_id = aws_instance.prem.id
}

# S3 Backup Bucket
resource "aws_s3_bucket" "prem_backups" {
  bucket_prefix = "prem-app-backups-"
}

resource "aws_s3_bucket_lifecycle_configuration" "prem_backups" {
  bucket = aws_s3_bucket.prem_backups.id
  
  rule {
    id     = "expire-old-backups"
    status = "Enabled"
    
    expiration {
      days = var.backup_retention_days
    }
  }
}

# KMS Key for OAuth Token Encryption
resource "aws_kms_key" "prem" {
  description             = "Prem App OAuth token encryption"
  deletion_window_in_days = 7
  enable_key_rotation     = true
  
  tags = {
    Name = "prem-app-kms"
  }
}

resource "aws_kms_alias" "prem" {
  name          = "alias/prem-app"
  target_key_id = aws_kms_key.prem.key_id
}

# Data source for Ubuntu AMI
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"] # Canonical
  
  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-22.04-amd64-server-*"]
  }
}
```

### variables.tf

```hcl
# infra/terraform/aws/variables.tf

variable "region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "domain" {
  description = "Domain name for the app (e.g., prem.yourcompany.com)"
  type        = string
}

variable "anthropic_api_key" {
  description = "Anthropic API key for Claude"
  type        = string
  sensitive   = true
}

variable "google_client_id" {
  description = "Google OAuth client ID"
  type        = string
}

variable "google_client_secret" {
  description = "Google OAuth client secret"
  type        = string
  sensitive   = true
}

variable "supabase_url" {
  description = "Supabase project URL"
  type        = string
}

variable "supabase_anon_key" {
  description = "Supabase anon key"
  type        = string
}

variable "telegram_bot_token" {
  description = "Telegram bot token (optional)"
  type        = string
  default     = ""
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.medium"
}

variable "volume_size_gb" {
  description = "Size of data volume in GB"
  type        = number
  default     = 100
}

variable "image_tag" {
  description = "Docker image tag to deploy"
  type        = string
  default     = "latest"
}

variable "backup_retention_days" {
  description = "Number of days to retain backups"
  type        = number
  default     = 30
}

variable "vpc_id" {
  description = "Existing VPC ID (leave empty to create new)"
  type        = string
  default     = ""
}

variable "subnet_id" {
  description = "Existing subnet ID (leave empty to create new)"
  type        = string
  default     = ""
}

variable "ssh_key_name" {
  description = "Name of AWS EC2 key pair for SSH access"
  type        = string
}

variable "ssh_allowed_cidrs" {
  description = "CIDR blocks allowed for SSH access"
  type        = list(string)
  default     = []
}
```

### outputs.tf

```hcl
# infra/terraform/aws/outputs.tf

output "app_url" {
  description = "URL to access the deployed app"
  value       = "https://${var.domain}"
}

output "ssh_command" {
  description = "Command to SSH into the instance"
  value       = "ssh -i ~/.ssh/${var.ssh_key_name}.pem ubuntu@${aws_instance.prem.public_ip}"
}

output "backup_bucket" {
  description = "S3 bucket name for backups"
  value       = aws_s3_bucket.prem_backups.id
}

output "instance_id" {
  description = "EC2 instance ID"
  value       = aws_instance.prem.id
}

output "kms_key_id" {
  description = "KMS key ID for OAuth token encryption"
  value       = aws_kms_key.prem.id
}
```

### cloud-init.yaml.tpl

```yaml
#cloud-config

package_update: true

packages:
  - docker.io
  - docker-compose
  - awscli
  - sqlite3
  - rclone

runcmd:
  # Mount data volume
  - mkdir -p /data
  - mkfs -t ext4 /dev/nvme1n1 || true
  - mount /dev/nvme1n1 /data
  - echo '/dev/nvme1n1 /data ext4 defaults,nofail 0 2' >> /etc/fstab
  
  # Create app directory
  - mkdir -p /opt/prem-app
  - cd /opt/prem-app
  
  # Download docker-compose.yaml
  - curl -o docker-compose.yaml https://raw.githubusercontent.com/premAI-io/prem-app/main/infra/docker/docker-compose.yaml
  - curl -o Caddyfile https://raw.githubusercontent.com/premAI-io/prem-app/main/infra/docker/Caddyfile
  - curl -o backup.sh https://raw.githubusercontent.com/premAI-io/prem-app/main/infra/docker/backup.sh
  - chmod +x backup.sh
  
  # Write environment files
  - |
    cat > .env.server <<EOF
    PORT=8787
    NODE_ENV=production
    DOMAIN=${domain}
    DATABASE_URL=sqlite:///data/users/%USER_ID%/memory.db
    STORAGE_ENDPOINT=https://s3.$(curl -s http://169.254.169.254/latest/meta-data/placement/region).amazonaws.com
    STORAGE_BUCKET=${backup_bucket}
    ANTHROPIC_API_KEY=${anthropic_api_key}
    GOOGLE_CLIENT_ID=${google_client_id}
    GOOGLE_CLIENT_SECRET=${google_client_secret}
    SUPABASE_URL=${supabase_url}
    SUPABASE_ANON_KEY=${supabase_anon_key}
    CHRONOGRAPH_URL=http://chronograph:8000
    KMS_KEY_ID=${kms_key_id}
    EOF
  
  - |
    cat > .env.chronograph <<EOF
    PORT=8000
    DATABASE_URL=sqlite:///data/chronograph/jobs.db
    EOF
  
  - |
    cat > .env.bot <<EOF
    TELEGRAM_BOT_TOKEN=${telegram_bot_token}
    AGENT_SERVER_URL=http://server:8787
    EOF
  
  # Configure Caddy
  - |
    cat > Caddyfile <<EOF
    ${domain} {
        reverse_proxy localhost:8787
    }
    EOF
  
  # Login to GHCR
  - echo "${ghcr_token}" | docker login ghcr.io -u ${ghcr_username} --password-stdin
  
  # Start services
  - docker compose up -d
  
  # Setup backup cron
  - echo "0 */6 * * * /opt/prem-app/backup.sh" | crontab -
  
  # Signal completion
  - echo "Setup complete" > /var/lib/cloud/instance/boot-finished
```

### terraform.tfvars.example

```hcl
# infra/terraform/aws/terraform.tfvars.example

# Required variables
# ==================

# Domain name for your Prem App instance
# Must point to the EC2 instance's public IP (via DNS A record)
domain = "prem.yourcompany.com"

# Anthropic API key for Claude
# Get from: https://console.anthropic.com/
anthropic_api_key = "sk-ant-api03-..."

# Google OAuth credentials
# Create at: https://console.cloud.google.com/apis/credentials
google_client_id = "your-client-id.apps.googleusercontent.com"
google_client_secret = "your-client-secret"

# Supabase project details
# Create at: https://supabase.com/
supabase_url = "https://your-project.supabase.co"
supabase_anon_key = "your-anon-key"

# AWS EC2 key pair name for SSH access
# Create at: https://console.aws.amazon.com/ec2/home#KeyPairs:
ssh_key_name = "your-key-pair-name"

# Optional variables
# ==================

# AWS region (default: us-east-1)
# region = "us-west-2"

# EC2 instance type (default: t3.medium)
# t3.medium: 2 vCPU, 4GB RAM (~$30/month)
# t3.large:  2 vCPU, 8GB RAM (~$60/month)
# instance_type = "t3.medium"

# Data volume size in GB (default: 100)
# volume_size_gb = 100

# Docker image tag (default: latest)
# image_tag = "v1.0.0"

# Backup retention in days (default: 30)
# backup_retention_days = 30

# Existing VPC/subnet (default: create new)
# Use this if you have an existing VPC you want to deploy into
# vpc_id = "vpc-xxxxxxxx"
# subnet_id = "subnet-xxxxxxxx"

# SSH access CIDR blocks (default: none)
# Add your office IP for SSH access
# ssh_allowed_cidrs = ["203.0.113.0/24"]

# Telegram bot token (optional)
# Get from @BotFather on Telegram
# telegram_bot_token = "xxxxxxxx:..."
```

## Usage

### Prerequisites

1. AWS CLI configured with credentials
2. Terraform installed
3. Domain DNS configured (A record → will get EC2 IP after apply)

### Deploy

```bash
cd infra/terraform/aws

# Copy and edit variables
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your values

# Initialize
terraform init

# Plan (review changes)
terraform plan

# Apply (create infrastructure)
terraform apply

# Output will show:
# - app_url: https://your-domain.com
# - ssh_command: ssh command to access instance
# - backup_bucket: S3 bucket name
```

### Post-Deploy

1. Update DNS A record to point to the EC2 public IP
2. Wait for Let's Encrypt certificate (automatic via Caddy)
3. Access your app at `https://your-domain.com`

### Destroy

```bash
terraform destroy
```

**Warning:** This will delete all data. Back up first!

## Future Modules

### GCP (Future)

Same pattern with GCE, Cloud Storage, Cloud KMS.

### Azure (Future)

Same pattern with VMs, Blob Storage, Azure Key Vault.

---

*See [Infrastructure Overview](../README.md) for architecture*  
*See [Docker Compose](../docker-compose.md) for runtime configuration*
