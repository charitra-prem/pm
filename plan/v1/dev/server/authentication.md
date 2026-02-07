# Server - Authentication

**Purpose:** OAuth, JWT validation, and KMS encryption

---

## Overview

The server handles authentication via OAuth 2.0 (Google) and JWT tokens. User OAuth tokens for external services are encrypted at rest using KMS.

## Authentication Flow

```
┌─────────────────────────────────────────────────────────────┐
│  1. User authenticates via desktop app                      │
│       │                                                     │
│       ▼                                                     │
│  2. Desktop app exchanges code for tokens                  │
│       │ POST /auth/exchange                                 │
│       ▼                                                     │
│  3. Server validates with OAuth provider                   │
│       │                                                     │
│       ▼                                                     │
│  4. Server creates JWT access token                        │
│       │                                                     │
│       ▼                                                     │
│  5. Desktop app stores tokens securely                     │
│       │                                                     │
│       ▼                                                     │
│  6. Subsequent requests use Bearer token                   │
│       │ Authorization: Bearer {jwt}                         │
│       ▼                                                     │
│  7. Server validates JWT on each request                   │
└─────────────────────────────────────────────────────────────┘
```

## OAuth Providers

### Google OAuth

**Configuration:**
```typescript
// src/auth/google.ts
import { OAuth2Client } from 'google-auth-library';

const googleClient = new OAuth2Client({
  clientId: process.env.GOOGLE_CLIENT_ID,
  clientSecret: process.env.GOOGLE_CLIENT_SECRET,
  redirectUri: 'http://localhost:9876/callback', // Desktop app
});

export async function validateGoogleCode(
  code: string,
  codeVerifier: string
): Promise<TokenPayload> {
  const { tokens } = await googleClient.getToken({
    code,
    codeVerifier,
  });
  
  // Verify ID token
  const ticket = await googleClient.verifyIdToken({
    idToken: tokens.id_token!,
    audience: process.env.GOOGLE_CLIENT_ID,
  });
  
  const payload = ticket.getPayload();
  
  return {
    userId: payload!.sub,
    email: payload!.email,
    name: payload!.name,
    picture: payload!.picture,
  };
}
```

### Supabase Auth

**Configuration:**
```typescript
// src/auth/supabase.ts
import { createClient } from '@supabase/supabase-js';

const supabase = createClient(
  process.env.SUPABASE_URL!,
  process.env.SUPABASE_SERVICE_ROLE_KEY!
);

export async function validateSupabaseToken(
  token: string
): Promise<User> {
  const { data: { user }, error } = await supabase.auth.getUser(token);
  
  if (error || !user) {
    throw new Error('Invalid token');
  }
  
  return {
    id: user.id,
    email: user.email!,
    name: user.user_metadata.name,
    picture: user.user_metadata.avatar_url,
  };
}
```

## JWT Implementation

### Token Generation

```typescript
// src/auth/jwt.ts
import jwt from 'jsonwebtoken';

const JWT_SECRET = process.env.JWT_SECRET!;
const ACCESS_TOKEN_EXPIRY = '15m';
const REFRESH_TOKEN_EXPIRY = '30d';

export interface TokenPayload {
  userId: string;
  email: string;
  type: 'access' | 'refresh';
}

export function generateTokens(user: User): Tokens {
  const accessToken = jwt.sign(
    { userId: user.id, email: user.email, type: 'access' },
    JWT_SECRET,
    { expiresIn: ACCESS_TOKEN_EXPIRY }
  );
  
  const refreshToken = jwt.sign(
    { userId: user.id, email: user.email, type: 'refresh' },
    JWT_SECRET,
    { expiresIn: REFRESH_TOKEN_EXPIRY }
  );
  
  return {
    accessToken,
    refreshToken,
    expiresAt: Date.now() + 15 * 60 * 1000, // 15 minutes
  };
}

export function verifyToken(token: string): TokenPayload {
  return jwt.verify(token, JWT_SECRET) as TokenPayload;
}
```

### Auth Middleware

```typescript
// src/api/middleware/auth.ts
import { verifyToken } from '../../auth/jwt';

export async function authMiddleware(c: Context, next: Next) {
  const authHeader = c.req.header('Authorization');
  
  if (!authHeader?.startsWith('Bearer ')) {
    return c.json({ error: 'Missing authorization header' }, 401);
  }
  
  const token = authHeader.substring(7);
  
  try {
    const payload = verifyToken(token);
    
    if (payload.type !== 'access') {
      return c.json({ error: 'Invalid token type' }, 401);
    }
    
    // Load user from database
    const user = await getUserById(payload.userId);
    
    if (!user) {
      return c.json({ error: 'User not found' }, 401);
    }
    
    // Attach user to context
    c.set('user', user);
    
    await next();
  } catch (error) {
    if (error instanceof jwt.TokenExpiredError) {
      return c.json({ error: 'Token expired' }, 401);
    }
    return c.json({ error: 'Invalid token' }, 401);
  }
}
```

## Token Exchange Endpoint

```typescript
// src/api/routes/auth.ts
import { Hono } from 'hono';
import { z } from 'zod';
import { validateGoogleCode } from '../../auth/google';
import { generateTokens } from '../../auth/jwt';
import { getOrCreateUser } from '../../db/users';

const exchangeSchema = z.object({
  code: z.string(),
  codeVerifier: z.string(),
  redirectUri: z.string(),
});

app.post('/auth/exchange', async (c) => {
  const body = exchangeSchema.parse(await c.req.json());
  
  // Validate with Google
  const googleUser = await validateGoogleCode(
    body.code,
    body.codeVerifier
  );
  
  // Get or create user in our database
  const user = await getOrCreateUser({
    id: googleUser.userId,
    email: googleUser.email,
    name: googleUser.name,
    picture: googleUser.picture,
  });
  
  // Initialize user workspace
  await workspaceManager.ensureUserWorkspace(user.id);
  
  // Generate JWT tokens
  const tokens = generateTokens(user);
  
  return c.json({
    data: {
      accessToken: tokens.accessToken,
      refreshToken: tokens.refreshToken,
      expiresAt: tokens.expiresAt,
      user: {
        id: user.id,
        email: user.email,
        name: user.name,
        picture: user.picture,
      },
    },
  });
});
```

## KMS Encryption

### OAuth Token Encryption

User OAuth tokens for external services (Gmail, Slack) are encrypted:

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

// Factory
export function createKMS(): KMSProvider {
  if (process.env.NODE_ENV === 'production') {
    if (!process.env.KMS_KEY_ID) {
      throw new Error('KMS_KEY_ID required in production');
    }
    return new AWSKMS(process.env.KMS_KEY_ID);
  }
  return new LocalKMS(process.env.KMS_KEY_PATH || './dev-key.bin');
}
```

### Storing OAuth Tokens

```typescript
// src/auth/oauth-tokens.ts
import { createKMS } from './kms';
import { userDb } from '../workspace/sqlite';

const kms = createKMS();

export async function storeOAuthToken(
  userId: string,
  provider: string,
  token: string
): Promise<void> {
  const encrypted = await kms.encrypt(token);
  
  const db = userDb.getSettingsDb(userId);
  db.prepare(`
    INSERT INTO oauth_tokens (provider, token, updated_at)
    VALUES (?, ?, CURRENT_TIMESTAMP)
    ON CONFLICT(provider) DO UPDATE SET
      token = excluded.token,
      updated_at = CURRENT_TIMESTAMP
  `).run(provider, encrypted);
}

export async function getOAuthToken(
  userId: string,
  provider: string
): Promise<string | null> {
  const db = userDb.getSettingsDb(userId);
  const row = db.prepare(
    'SELECT token FROM oauth_tokens WHERE provider = ?'
  ).get(provider) as { token: string } | undefined;
  
  if (!row) return null;
  
  return kms.decrypt(row.token);
}
```

## Security Best Practices

1. **Short-lived access tokens** (15 minutes)
2. **Long-lived refresh tokens** (30 days)
3. **Token binding** - Tokens tied to device/session
4. **Encryption at rest** - OAuth tokens encrypted
5. **HTTPS only** - All auth traffic encrypted
6. **PKCE** - Required for public clients
7. **State parameter** - Prevents CSRF

## Testing

```typescript
// tests/auth.test.ts
describe('Authentication', () => {
  it('should exchange code for tokens', async () => {
    const response = await request(app)
      .post('/auth/exchange')
      .send({
        code: 'valid-code',
        codeVerifier: 'verifier',
        redirectUri: 'http://localhost:9876/callback',
      });
    
    expect(response.status).toBe(200);
    expect(response.body.data.accessToken).toBeDefined();
    expect(response.body.data.refreshToken).toBeDefined();
  });
  
  it('should reject invalid tokens', async () => {
    const response = await request(app)
      .get('/threads')
      .set('Authorization', 'Bearer invalid-token');
    
    expect(response.status).toBe(401);
  });
  
  it('should encrypt and decrypt OAuth tokens', async () => {
    const token = 'sensitive-oauth-token';
    const encrypted = await kms.encrypt(token);
    const decrypted = await kms.decrypt(encrypted);
    
    expect(decrypted).toBe(token);
    expect(encrypted).not.toBe(token);
  });
});
```

---

*See [Server Overview](./README.md) for server architecture*  
*See [Desktop Authentication](../desktop/authentication.md) for client flow*
