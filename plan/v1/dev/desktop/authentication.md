# Desktop Client - Authentication

**Purpose:** OAuth flow implementation in the desktop app

---

## Overview

The desktop app uses OAuth 2.0 with PKCE (Proof Key for Code Exchange) for authentication. Since desktop apps are public clients (cannot securely store client secrets), PKCE is required for security.

## Authentication Flow

```
┌─────────────────────────────────────────────────────────────┐
│  OAuth Flow with Local Callback Server                      │
│                                                              │
│  1. User clicks "Sign in"                                   │
│       │                                                     │
│       ▼                                                     │
│  2. Rust: Start local HTTP server on port 9876             │
│       │                                                     │
│       ▼                                                     │
│  3. Open browser → OAuth URL                                │
│       (redirect_uri = http://localhost:9876/callback)      │
│       (code_challenge = SHA256(code_verifier)) ← PKCE      │
│       │                                                     │
│       ▼                                                     │
│  4. User authenticates in browser                          │
│       │                                                     │
│       ▼                                                     │
│  5. Redirected to localhost:9876/callback?code=...         │
│       │                                                     │
│       ▼                                                     │
│  6. Rust callback server:                                   │
│       - Extracts authorization code                         │
│       - Exchanges code + code_verifier for tokens          │
│       - Emits "auth-callback" event to frontend            │
│       - Shows "close tab" page in browser                  │
│       - Shuts down server                                   │
│       │                                                     │
│       ▼                                                     │
│  7. Frontend receives tokens                               │
│       - Stores in tauri-plugin-store                       │
│       - Initializes api-client                             │
└─────────────────────────────────────────────────────────────┘
```

## Why Local Callback Server?

**Alternative: Deep Links**
- Deep links (e.g., `prem://callback`) are fragile
- Don't work consistently across platforms
- Harder to debug

**Local Server Advantages:**
- Works reliably on all platforms
- Easy to debug (just visit localhost)
- No platform-specific configuration
- Proven pattern (used by many desktop apps)

## Implementation

### Rust: Local HTTP Server

```rust
// src-tauri/src/auth_server.rs
use std::net::TcpListener;
use std::thread;
use tauri::Emitter;
use tiny_http::{Server, Response};

pub fn start_auth_server(app_handle: tauri::AppHandle) {
    thread::spawn(move || {
        let server = Server::http("127.0.0.1:9876").unwrap();
        
        for request in server.incoming_requests() {
            let url = request.url();
            
            // Parse callback URL
            if url.starts_with("/callback") {
                // Extract code and state from query params
                let params = parse_query_string(url);
                let code = params.get("code");
                let state = params.get("state");
                
                // Emit event to frontend
                app_handle.emit("auth-callback", serde_json::json!({
                    "code": code,
                    "state": state,
                })).unwrap();
                
                // Send success page to browser
                let response = Response::from_string(
                    include_str!("../assets/auth_success.html")
                );
                request.respond(response).unwrap();
                
                // Shutdown server after handling callback
                break;
            }
        }
    });
}

fn parse_query_string(url: &str) -> HashMap<String, String> {
    // Parse query parameters from URL
    // ...
}
```

### Frontend: Auth Flow

```typescript
// apps/desktop/src/auth.ts
import { Store } from '@tauri-apps/plugin-store';
import { invoke } from '@tauri-apps/api/core';

interface Tokens {
  access_token: string;
  refresh_token: string;
  expires_at: number;
}

// Start OAuth flow
export async function startAuth(): Promise<void> {
  // Generate PKCE parameters
  const codeVerifier = generateCodeVerifier();
  const codeChallenge = await generateCodeChallenge(codeVerifier);
  const state = generateState();
  
  // Store code verifier for later
  await storeCodeVerifier(codeVerifier);
  await storeState(state);
  
  // Start local server
  await invoke('start_auth_server');
  
  // Build OAuth URL
  const authUrl = buildAuthUrl({
    clientId: env.VITE_GOOGLE_CLIENT_ID,
    redirectUri: 'http://localhost:9876/callback',
    codeChallenge,
    state,
  });
  
  // Open browser
  await invoke('open_browser', { url: authUrl });
}

// Handle callback from Rust
export async function handleAuthCallback(code: string, state: string): Promise<void> {
  // Verify state matches
  const storedState = await getStoredState();
  if (state !== storedState) {
    throw new Error('State mismatch - possible CSRF attack');
  }
  
  // Get code verifier
  const codeVerifier = await getStoredCodeVerifier();
  
  // Exchange code for tokens
  const tokens = await exchangeCodeForTokens({
    code,
    codeVerifier,
    redirectUri: 'http://localhost:9876/callback',
  });
  
  // Store tokens securely
  await storeTokens(tokens);
  
  // Clear temporary storage
  await clearCodeVerifier();
  await clearState();
}

// Exchange code for tokens
async function exchangeCodeForTokens(params: {
  code: string;
  codeVerifier: string;
  redirectUri: string;
}): Promise<Tokens> {
  const response = await fetch(`${baseUrl}/auth/exchange`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      code: params.code,
      code_verifier: params.codeVerifier,
      redirect_uri: params.redirectUri,
    }),
  });
  
  if (!response.ok) {
    throw new Error('Token exchange failed');
  }
  
  return response.json();
}
```

### Token Storage

```typescript
// apps/desktop/src/auth.ts
const store = await Store.load('auth.json');

export async function storeTokens(tokens: Tokens): Promise<void> {
  await store.set('tokens', tokens);
  await store.save();
}

export async function getAccessToken(): Promise<string | null> {
  const tokens = await store.get<Tokens>('tokens');
  
  if (!tokens) return null;
  
  // Check if token is expired
  if (Date.now() >= tokens.expires_at * 1000) {
    // Try to refresh
    const newTokens = await refreshTokens(tokens.refresh_token);
    await storeTokens(newTokens);
    return newTokens.access_token;
  }
  
  return tokens.access_token;
}

export async function clearTokens(): Promise<void> {
  await store.delete('tokens');
  await store.save();
}
```

## PKCE Implementation

```typescript
// apps/desktop/src/auth/pkce.ts

// Generate random code verifier
export function generateCodeVerifier(): string {
  const array = new Uint8Array(32);
  crypto.getRandomValues(array);
  return base64URLEncode(array);
}

// Generate code challenge from verifier
export async function generateCodeChallenge(verifier: string): Promise<string> {
  const encoder = new TextEncoder();
  const data = encoder.encode(verifier);
  const digest = await crypto.subtle.digest('SHA-256', data);
  return base64URLEncode(new Uint8Array(digest));
}

// Base64URL encoding (no padding, no +/)
function base64URLEncode(buffer: Uint8Array): string {
  return btoa(String.fromCharCode(...buffer))
    .replace(/\+/g, '-')
    .replace(/\//g, '_')
    .replace(/=/g, '');
}

// Generate random state parameter
export function generateState(): string {
  const array = new Uint8Array(16);
  crypto.getRandomValues(array);
  return base64URLEncode(array);
}
```

## Token Lifecycle

| Token | Lifetime | Usage |
|-------|----------|-------|
| **Access Token** | 15 minutes | API requests (Authorization header) |
| **Refresh Token** | 30 days | Get new access tokens |

### Auto-Refresh

```typescript
// apps/desktop/src/api/client.ts
export async function apiFetch(url: string, options: RequestInit = {}): Promise<Response> {
  const token = await getAccessToken();
  
  const response = await fetch(url, {
    ...options,
    headers: {
      ...options.headers,
      Authorization: `Bearer ${token}`,
    },
  });
  
  // If 401, try to refresh
  if (response.status === 401) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      // Retry with new token
      return apiFetch(url, options);
    } else {
      // Refresh failed, redirect to login
      await clearTokens();
      window.location.href = '/login';
    }
  }
  
  return response;
}
```

## Security Considerations

1. **PKCE Required** - Desktop apps are public clients
2. **State Parameter** - Prevents CSRF attacks
3. **Secure Storage** - tauri-plugin-store encrypts at rest
4. **Short-lived Tokens** - 15 min access tokens
5. **Token Binding** - Tokens tied to device

## Error Handling

```typescript
// apps/desktop/src/auth.ts
export class AuthError extends Error {
  constructor(
    message: string,
    public code: string,
    public recoverable: boolean
  ) {
    super(message);
  }
}

// Handle specific errors
export function handleAuthError(error: AuthError): void {
  switch (error.code) {
    case 'invalid_grant':
      // Code expired or used
      showError('Login session expired. Please try again.');
      break;
    case 'server_error':
      // Server error
      showError('Authentication service unavailable. Please try later.');
      break;
    default:
      showError('Authentication failed. Please try again.');
  }
}
```

## Testing

```typescript
// tests/auth.test.ts
describe('Authentication', () => {
  it('should generate valid PKCE parameters', async () => {
    const verifier = generateCodeVerifier();
    const challenge = await generateCodeChallenge(verifier);
    
    expect(verifier).toHaveLength(43);
    expect(challenge).toHaveLength(43);
  });
  
  it('should store and retrieve tokens', async () => {
    const tokens = {
      access_token: 'test-access',
      refresh_token: 'test-refresh',
      expires_at: Date.now() / 1000 + 900,
    };
    
    await storeTokens(tokens);
    const retrieved = await getAccessToken();
    
    expect(retrieved).toBe('test-access');
  });
  
  it('should detect expired tokens', async () => {
    const expiredTokens = {
      access_token: 'expired',
      refresh_token: 'refresh',
      expires_at: Date.now() / 1000 - 100, // Expired
    };
    
    await storeTokens(expiredTokens);
    
    // Should trigger refresh
    const token = await getAccessToken();
    expect(refreshTokens).toHaveBeenCalled();
  });
});
```

---

*See [Desktop Overview](./README.md) for desktop architecture*  
*See [SDK Integration](./sdk-integration.md) for SDK usage*
