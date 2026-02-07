# Desktop Client - SDK Integration

**Purpose:** How the desktop app integrates with @kortix/react-sdk

---

## Overview

The desktop app uses `@kortix/react-sdk` for all chat, agent, streaming, and file management UI. The SDK provides a comprehensive set of React hooks, components, and utilities that eliminate the need for custom chat components.

## What the SDK Provides

### React Hooks (50+)

| Domain | Hooks | Purpose |
|--------|-------|---------|
| **Threads** | `useThreads`, `useThreadQuery`, `useCreateThreadMutation`, `useDeleteThreadMutation` | Thread CRUD operations |
| **Messages** | `useMessagesQuery`, `useAddUserMessageMutation` | Message handling |
| **Agent** | `useStartAgentMutation`, `useStopAgentMutation`, `useAgentStream` | Agent execution |
| **Files** | `useFileContentQuery`, `useDirectoryQuery`, `useFileUpload`, `useFileDelete` | File operations |
| **Sandbox** | `useSandboxStatus`, `useStartSandbox`, `useStopSandbox` | Sandbox management |

### UI Components (30+)

| Component | Purpose |
|-----------|---------|
| `ChatInput` | Message input with attachments |
| `AssistantMessage` | Render agent responses |
| `StreamingText` | Animated text streaming |
| `ReasoningSection` | Show agent reasoning |
| `KortixComputer` | Side panel for tool outputs |
| File editors (CodeMirror, Tiptap) | Edit code and rich text |

### Tool View Renderers

The SDK includes 30+ renderers for different tool outputs:
- Code execution results
- File previews
- Web search results
- Chart/visualization outputs
- And more...

### Streaming Infrastructure

- **SSE (Server-Sent Events)** for real-time updates
- **Auto-reconnect** with exponential backoff (1s → 30s, 5 attempts)
- **Heartbeat** (10s client / 30s server)
- **Resumable** via event IDs

### Caching

- **React Query** for server state (staleTime 2-5 min)
- **Optimistic stores** for UI state
  - `useMessageQueueStore`
  - `useOptimisticFilesStore`

## SDK Integration

### Setup

```typescript
// apps/desktop/src/app.tsx
import { KortixProvider } from '@kortix/react-sdk';
import { getApiBaseUrl } from './lib/config';
import { getAccessToken, handleTokenExpired } from './auth';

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
        getAccessToken,                    // reads from tauri-plugin-store
        onTokenExpired: handleTokenExpired, // attempt refresh or show login
        onAuthError: (err) => console.error('Auth error:', err),
      }}
      adapter="mastra"                     // uses built-in MastraAdapter
    >
      <RouterProvider router={router} />
    </KortixProvider>
  );
}
```

### Using SDK Hooks

```typescript
// apps/desktop/src/components/Chat.tsx
import { 
  useThreads, 
  useMessagesQuery, 
  useAddUserMessageMutation,
  useAgentStream 
} from '@kortix/react-sdk';

function Chat() {
  const { data: threads } = useThreads();
  const [activeThread, setActiveThread] = useState(null);
  
  const { data: messages } = useMessagesQuery(activeThread?.id);
  const sendMessage = useAddUserMessageMutation();
  const { stream, isStreaming } = useAgentStream();
  
  const handleSend = async (text: string) => {
    await sendMessage.mutateAsync({
      threadId: activeThread.id,
      content: text,
    });
    
    // Start agent stream
    stream({
      threadId: activeThread.id,
      onChunk: (chunk) => console.log('Received:', chunk),
    });
  };
  
  return (
    <div>
      <ThreadList 
        threads={threads} 
        activeId={activeThread?.id}
        onSelect={setActiveThread}
      />
      <MessageList messages={messages} />
      <ChatInput 
        onSend={handleSend}
        disabled={isStreaming}
      />
    </div>
  );
}
```

### File Operations

```typescript
// apps/desktop/src/components/FileManager.tsx
import { 
  useDirectoryQuery, 
  useFileContentQuery,
  useFileUpload,
  useFileDelete 
} from '@kortix/react-sdk';

function FileManager() {
  const { data: files } = useDirectoryQuery('/');
  const upload = useFileUpload();
  const deleteFile = useFileDelete();
  
  const handleUpload = async (file: File) => {
    await upload.mutateAsync({
      path: `/uploads/${file.name}`,
      file,
    });
  };
  
  return (
    <div>
      <FileList 
        files={files}
        onDelete={(path) => deleteFile.mutate(path)}
      />
      <FileUpload onUpload={handleUpload} />
    </div>
  );
}
```

## Custom Routes (Not in SDK)

The SDK doesn't cover all routes. For these, use thin custom wrappers:

### Tasks API

```typescript
// apps/desktop/src/api/tasks.ts
import { taskSchema, taskArraySchema } from '@prem-app/contracts';

const baseUrl = await getApiBaseUrl();
const token = await getAccessToken();

export async function getTasks(): Promise<Task[]> {
  const res = await fetch(`${baseUrl}/tasks`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return taskArraySchema.parse(await res.json());
}

export async function createTask(task: CreateTaskInput): Promise<Task> {
  const res = await fetch(`${baseUrl}/tasks`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(task),
  });
  return taskSchema.parse(await res.json());
}
```

### Settings API

```typescript
// apps/desktop/src/api/settings.ts
import { settingsSchema } from '@prem-app/contracts';

export async function getSettings(): Promise<Settings> {
  const res = await fetch(`${baseUrl}/settings`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return settingsSchema.parse(await res.json());
}

export async function updateSettings(settings: Partial<Settings>): Promise<Settings> {
  const res = await fetch(`${baseUrl}/settings`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(settings),
  });
  return settingsSchema.parse(await res.json());
}
```

### Auth Exchange

```typescript
// apps/desktop/src/auth.ts
export async function exchangeCodeForTokens(code: string): Promise<Tokens> {
  const res = await fetch(`${baseUrl}/auth/exchange`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code }),
  });
  return tokensSchema.parse(await res.json());
}
```

## SDK vs Custom Code

| Feature | SDK Provides | Custom Code Needed |
|---------|-------------|-------------------|
| Chat UI | ✅ All components | ❌ None |
| Agent streaming | ✅ Built-in | ❌ None |
| Thread management | ✅ Hooks | ❌ None |
| File operations | ✅ Hooks | ❌ None |
| Tasks | ❌ | ✅ API wrapper |
| Settings | ❌ | ✅ API wrapper |
| Auth exchange | ❌ | ✅ API wrapper |
| User profile | ❌ | ✅ Display component |

## Benefits of Using SDK

1. **Faster Development** - No need to build chat components
2. **Consistent UX** - Standardized UI patterns
3. **Battle-tested** - Production-ready components
4. **Auto-reconnect** - Resilient streaming
5. **Caching** - Optimized data fetching
6. **Tool Views** - 30+ renderers for agent outputs

## When to Extend

Extend the SDK when:
- Need custom business logic
- Routes not covered by SDK
- Custom UI components
- Integration with desktop-specific features (filesystem, notifications)

---

*See [Desktop Overview](./README.md) for desktop architecture*  
*See [Authentication](./authentication.md) for auth implementation*
