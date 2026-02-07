# Desktop Client

**Repository:** premAI-io/premapp  
**Location:** `apps/desktop/`  
**Technology:** Tauri 2.x + React 19

---

## Overview

The desktop client is a native Mac application built with Tauri 2.x. It provides the primary user interface for interacting with AI agents, featuring a rich chat experience, file management, and seamless integration with the agent server.

## Architecture

```
apps/desktop/
├── src/                      # React 19 frontend
│   ├── app.tsx              # Main app with KortixProvider
│   ├── auth.ts              # Authentication logic
│   ├── lib/
│   │   └── config.ts        # Server URL resolution
│   ├── env.ts               # Environment validation
│   └── ...
├── src-tauri/               # Rust backend
│   ├── src/
│   │   └── auth_server.rs   # Local OAuth callback server
│   └── Cargo.toml
└── ...
```

## Key Technologies

- **Tauri 2.x** - Rust-based desktop framework
- **React 19** - Frontend UI library
- **@kortix/react-sdk** - Chat, agent, streaming UI components
- **tauri-plugin-store** - Encrypted local storage
- **@t3-oss/env-core** - Environment validation

## Integration Points

### Kortix SDK

The desktop app uses `@kortix/react-sdk` for all chat, agent, streaming, and file management. The SDK provides:

- **50+ React hooks** for threads, messages, agents, files
- **30+ tool view renderers** for agent outputs
- **SSE streaming** with auto-reconnect
- **React Query caching**

```typescript
// apps/desktop/src/app.tsx
import { KortixProvider } from '@kortix/react-sdk';
import { getApiBaseUrl } from './lib/config';
import { getAccessToken } from './auth';

function App() {
  const [baseUrl, setBaseUrl] = useState('');
  
  useEffect(() => {
    getApiBaseUrl().then(setBaseUrl);
  }, []);
  
  if (!baseUrl) return null;
  
  return (
    <KortixProvider
      config={{
        baseUrl,
        getAccessToken,
        onTokenExpired: handleTokenExpired,
      }}
      adapter="mastra"
    >
      <RouterProvider router={router} />
    </KortixProvider>
  );
}
```

### Custom API Wrappers

Routes not covered by the SDK need thin custom wrappers:

```typescript
// apps/desktop/src/api/tasks.ts
import { taskSchema } from '@prem-app/contracts';

export async function getTasks() {
  const res = await fetch(`${baseUrl}/tasks`, {
    headers: { Authorization: `Bearer ${await getAccessToken()}` }
  });
  return taskSchema.array().parse(await res.json());
}
```

**Routes requiring custom wrappers:**
- `GET/POST/PUT/DELETE /tasks`
- `GET/PUT /settings`
- `POST /auth/exchange`

## Server URL Resolution

The desktop app supports multiple deployment modes via runtime configuration:

**Resolution order (first match wins):**
1. `tauri-plugin-store` ("api_url" key) - runtime override
2. `VITE_API_URL` env var - build-time default
3. Hardcoded fallback - "https://api.prem.app"

```typescript
// apps/desktop/src/lib/config.ts
import { Store } from '@tauri-apps/plugin-store';

let _store: Store | null = null;
async function getStore() {
  if (!_store) _store = await Store.load('settings.json');
  return _store;
}

export async function getApiBaseUrl(): Promise<string> {
  const store = await getStore();
  const override = await store.get<string>('api_url');
  if (override) return override;
  return import.meta.env.VITE_API_URL ?? 'https://api.prem.app';
}

export async function setApiBaseUrl(url: string): Promise<void> {
  const store = await getStore();
  await store.set('api_url', url);
  await store.save();
}
```

## Authentication

### OAuth Flow with Local Callback Server

Desktop apps are public clients (can't store secrets), so they use PKCE:

```
1. User clicks "Sign in"
2. Rust: start local HTTP server on port 9876
3. Open browser → Supabase/Google OAuth URL
   (redirect_uri = http://localhost:9876/callback)
   (code_challenge = SHA256(code_verifier)) ← PKCE
4. User authenticates → redirected to localhost:9876/callback?code=...
5. Rust callback server:
   - Extracts authorization code
   - Exchanges code + code_verifier for tokens
   - Emits "auth-callback" event to frontend
   - Shows "You can close this tab" page
   - Shuts down server
6. Frontend stores tokens in tauri-plugin-store
```

**Key Files:**
- `src-tauri/src/auth_server.rs` - Local HTTP server
- `src/auth.ts` - Frontend auth state
- `src/api/routes/auth.ts` - Server's token exchange endpoint

### Token Storage

Tokens are stored in the encrypted app data directory:

```
~/Library/Application Support/com.prem-ai.prem-app/
├── settings.json          # tauri-plugin-store
└── ...
```

**Token lifecycle:**
- Access tokens: 15 min lifetime
- Refresh tokens: 30 days lifetime
- Auto-refresh on 401 responses
- Login screen on refresh failure

## Environment Configuration

### Environment Variables

```typescript
// apps/desktop/src/env.ts
import { createEnv } from '@t3-oss/env-core';
import { z } from 'zod';

export const env = createEnv({
  clientPrefix: 'VITE_',
  client: {
    VITE_API_URL: z.string().url().default('http://localhost:8787'),
    VITE_SUPABASE_URL: z.string().url().optional(),
    VITE_SUPABASE_ANON_KEY: z.string().optional(),
    VITE_GOOGLE_CLIENT_ID: z.string().optional(),
  },
  runtimeEnv: import.meta.env,
});
```

### .env.sample

```bash
# apps/desktop/.env.sample
VITE_API_URL=http://localhost:8787
VITE_SUPABASE_URL=https://your-project.supabase.co
VITE_SUPABASE_ANON_KEY=your-anon-key
VITE_GOOGLE_CLIENT_ID=your-google-client-id
```

## Build & Deployment

### Development

```bash
# Start desktop app in dev mode
pnpm dev:desktop

# Or with turbo
pnpm turbo tauri:dev --filter=@prem-app/desktop
```

### Production Build

Build-time URL injection via environment variables:

```yaml
# .github/workflows/desktop-cd.yaml
- run: pnpm -F @prem-app/desktop tauri build
  env:
    VITE_API_URL: "https://api.prem.app"
    VITE_SUPABASE_URL: ${{ secrets.VITE_SUPABASE_URL }}
    VITE_SUPABASE_ANON_KEY: ${{ secrets.VITE_SUPABASE_ANON_KEY }}
    VITE_GOOGLE_CLIENT_ID: ${{ secrets.VITE_GOOGLE_CLIENT_ID }}
```

### Per-Channel Configs

- `tauri.conf.json` - base config (dev defaults)
- `tauri.conf.staging.json` - staging overrides
- `tauri.conf.stable.json` - production overrides

## Self-Hosted Enterprise Flow

Enterprise customers can use the standard binary with their own server:

```
First launch → Login screen
  │
  ├── Default: "Sign in" → uses build-time URL
  │
  └── Self-hosted: "Self-hosted?" link → text input
        │
        ├── User enters: https://prem.acme-corp.com
        ├── App validates: GET https://prem.acme-corp.com/health
        │     ├── 200 OK → save to store, proceed
        │     └── Error → show "Cannot reach server"
        └── Subsequent launches use saved URL
```

**Settings page:**
- Shows current server URL
- "Change server" button → re-validates + saves
- "Reset to default" → clears store override

---

*See [SDK Integration](./sdk-integration.md) for Kortix SDK details*  
*See [Authentication](./authentication.md) for OAuth implementation*  
*See [Build & Deployment](./build-deployment.md) for CI/CD*
