# Secrets Management

**Purpose:** Secure handling of API keys, tokens, and credentials

---

## Overview

Prem App V1 handles multiple types of secrets across different environments. This document outlines the secrets strategy, encryption mechanisms, and best practices.

## Secret Types

### 1. Application Secrets

**Server-side API keys:**
- Anthropic API key (Claude)
- Supabase service role key
- Storage credentials (S3/R2)

**OAuth credentials:**
- Google OAuth client ID/secret
- Supabase anon key

### 2. User Secrets

**OAuth tokens:**
- Google refresh tokens
- Slack tokens
- Gmail tokens

**Encrypted at rest** using KMS

### 3. Infrastructure Secrets

**Terraform variables:**
- AWS credentials
- Cloudflare API tokens
- SSH keys

## Secrets Strategy by Environment

| Environment | Mechanism | Notes |
|-------------|-----------|-------|
| **Local dev** | `.env` files (gitignored) | Never commit secrets |
| **Prem production** | `.env` files on VM | Managed manually or via deploy script |
| **Enterprise VPC** | Terraform writes `.env` files | Sensitive vars marked `sensitive = true` |

## Encryption Architecture

### OAuth Token Encryption

User OAuth tokens (Google, Slack, etc.) are encrypted before storage:

```
┌─────────────────────────────────────────────────────────────┐
│  Encryption Flow                                            │
│                                                              │
│  1. User authenticates with Google                          │
│  2. Server receives refresh token                           │
│  3. Server encrypts token with KMS                          │
│  4. Encrypted token stored in SQLite                        │
│  5. When needed, decrypt with KMS                           │
└─────────────────────────────────────────────────────────────┘
```

### KMS Implementation

```typescript
// src/auth/kms.ts
export interface KMSProvider {
  encrypt(plaintext: string): Promise<string>;
  decrypt(ciphertext: string): Promise<string>;
}

// AWS KMS implementation
export class AWSKMS implements KMSProvider {
  private client: AWS.KMS;
  private keyId: string;
  
  constructor(keyId: string) {
    this.client = new AWS.KMS();
    this.keyId = keyId;
  }
  
  async encrypt(plaintext: string): Promise<string> {
    const result = await this.client.encrypt({
      KeyId: this.keyId,
      Plaintext: Buffer.from(plaintext),
    }).promise();
    
    return result.CiphertextBlob?.toString('base64') || '';
  }
  
  async decrypt(ciphertext: string): Promise<string> {
    const result = await this.client.decrypt({
      CiphertextBlob: Buffer.from(ciphertext, 'base64'),
    }).promise();
    
    return result.Plaintext?.toString() || '';
  }
}

// Local/dev implementation (NOT for production)
export class LocalKMS implements KMSProvider {
  private key: Buffer;
  
  constructor(keyPath: string) {
    this.key = fs.readFileSync(keyPath);
  }
  
  async encrypt(plaintext: string): Promise<string> {
    // Simple AES encryption for dev only
    const cipher = crypto.createCipher('aes-256-cbc', this.key);
    let encrypted = cipher.update(plaintext, 'utf8', 'hex');
    encrypted += cipher.final('hex');
    return encrypted;
  }
  
  async decrypt(ciphertext: string): Promise<string> {
    const decipher = crypto.createDecipher('aes-256-cbc', this.key);
    let decrypted = decipher.update(ciphertext, 'hex', 'utf8');
    decrypted += decipher.final('utf8');
    return decrypted;
  }
}

// Factory function
export function createKMS(): KMSProvider {
  if (process.env.NODE_ENV === 'production') {
    if (!process.env.KMS_KEY_ID) {
      throw new Error('KMS_KEY_ID required in production');
    }
    return new AWSKMS(process.env.KMS_KEY_ID);
  }
  
  // Dev mode
  return new LocalKMS(process.env.KMS_KEY_PATH || './dev-key.bin');
}
```

### Startup Check

```typescript
// src/index.ts
if (process.env.NODE_ENV === 'production') {
  if (!process.env.KMS_KEY_ID) {
    console.error('ERROR: KMS_KEY_ID required in production');
    process.exit(1);
  }
}
```

## Environment Files

### .env.server

```bash
# Required
ANTHROPIC_API_KEY=sk-ant-api03-...
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key

# OAuth
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret

# Storage
STORAGE_ENDPOINT=https://your-account.r2.cloudflarestorage.com
STORAGE_ACCESS_KEY=your-access-key
STORAGE_SECRET_KEY=your-secret-key

# KMS (production only)
KMS_KEY_ID=arn:aws:kms:us-east-1:123456789:key/your-key-id

# Optional
TELEGRAM_BOT_TOKEN=your-bot-token
```

### .env.server.sample

```bash
# Copy to .env.server and fill in values
ANTHROPIC_API_KEY=
SUPABASE_URL=
SUPABASE_ANON_KEY=
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
STORAGE_ENDPOINT=
STORAGE_ACCESS_KEY=
STORAGE_SECRET_KEY=
```

## Terraform Secrets

### Sensitive Variables

```hcl
# infra/terraform/aws/variables.tf
variable "anthropic_api_key" {
  description = "Anthropic API key"
  type        = string
  sensitive   = true  # Hidden from plan output
}

variable "google_client_secret" {
  description = "Google OAuth client secret"
  type        = string
  sensitive   = true
}
```

### Passing Secrets

```bash
# Option 1: terraform.tfvars (don't commit!)
anthropic_api_key = "sk-ant-api03-..."

# Option 2: Environment variables
export TF_VAR_anthropic_api_key="sk-ant-api03-..."
terraform apply

# Option 3: CLI
terraform apply -var="anthropic_api_key=sk-ant-api03-..."
```

### State Security

Terraform state contains sensitive values:

```bash
# Use S3 backend with encryption
terraform {
  backend "s3" {
    bucket         = "my-terraform-state"
    key            = "prem-app/terraform.tfstate"
    region         = "us-east-1"
    encrypt        = true
    kms_key_id     = "arn:aws:kms:..."
  }
}
```

## Best Practices

### 1. Never Commit Secrets

```bash
# .gitignore
.env
.env.*
!.env.sample
*.pem
*.key
dev-key.bin
```

### 2. Rotate Regularly

**Application secrets:**
- Rotate API keys every 90 days
- Rotate OAuth credentials yearly
- Document rotation procedure

**User tokens:**
- Respect provider expiration
- Handle refresh token rotation
- Revoke on logout

### 3. Least Privilege

**AWS IAM:**
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "kms:Encrypt",
        "kms:Decrypt"
      ],
      "Resource": "arn:aws:kms:us-east-1:123456789:key/*"
    }
  ]
}
```

**Storage:**
- Separate buckets per environment
- Bucket policies restrict access
- Enable versioning and logging

### 4. Audit Access

**CloudTrail (AWS):**
- Log all KMS API calls
- Alert on unusual patterns
- Review monthly

**Application logs:**
- Never log secrets
- Log access attempts
- Monitor error rates

## Secret Rotation Procedure

### Application Secrets

```bash
# 1. Generate new secret
# (via provider console or API)

# 2. Update environment on server
ssh ubuntu@your-server
nano /opt/prem-app/.env.server
# Edit secret

# 3. Restart services
cd /opt/prem-app
docker compose restart server

# 4. Verify
curl http://localhost:8787/health

# 5. Revoke old secret
# (via provider console)
```

### KMS Keys

```bash
# 1. Create new KMS key
aws kms create-key --description "Prem App V2"

# 2. Re-encrypt existing data
# (custom script to decrypt with old, encrypt with new)

# 3. Update environment
export KMS_KEY_ID=new-key-id
docker compose restart server

# 4. Schedule old key deletion (30-day waiting period)
aws kms schedule-key-deletion --key-id old-key-id
```

## Troubleshooting

### KMS Access Denied

```bash
# Check IAM permissions
aws kms decrypt --ciphertext-blob fileb://encrypted.txt

# Verify key policy
aws kms get-key-policy --key-id your-key-id --policy-name default
```

### Token Decryption Fails

```bash
# Check KMS key ID matches
# Check region matches
# Verify key is enabled
aws kms describe-key --key-id your-key-id
```

### Missing Secrets

```bash
# Check .env file exists
ls -la /opt/prem-app/.env.server

# Check environment loaded
docker compose exec server env | grep ANTHROPIC
```

---

*See [Infrastructure Overview](../README.md) for architecture*  
*See [Terraform](../terraform.md) for KMS key provisioning*  
*See [Storage](../storage.md) for backup encryption*
