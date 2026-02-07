# Sandboxing Architecture

**Purpose:** Multi-layer security for agent code execution

---

## Overview

Prem App V1 implements a multi-layer sandboxing architecture to securely execute agent code while preventing escapes, resource exhaustion, and unauthorized access.

## Architecture Layers

```
┌─────────────────────────────────────────────────────────────┐
│  Layer 3: File Sandbox Tool                                 │
│  - Path validation                                          │
│  - Per-user workspace enforcement                          │
│  - Agent-facing interface                                   │
└──────────────────────────┬──────────────────────────────────┘
                           │ calls
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Layer 2: Custom Local Sandbox (ManagedSandbox)            │
│  - Per-user concurrency limits                              │
│  - Server-wide capacity management                          │
│  - Resource controls (systemd-run + prlimit)               │
│  - Disk quota enforcement                                   │
└──────────────────────────┬──────────────────────────────────┘
                           │ wraps command
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Layer 1: bwrap (bubblewrap)                               │
│  - Linux namespaces (process isolation)                    │
│  - Network blocking by default                             │
│  - Filesystem restrictions                                  │
│  - Low overhead                                             │
└─────────────────────────────────────────────────────────────┘
```

## Layer 1: bwrap (bubblewrap)

**Purpose:** Process-level isolation using Linux namespaces

**What it does:**
- Creates isolated mount namespace
- Blocks network access by default
- Restricts filesystem visibility
- Runs with minimal privileges

**Implementation:**

```bash
# Typical bwrap invocation
bwrap \
  --unshare-all \
  --die-with-parent \
  --ro-bind /usr /usr \
  --ro-bind /lib /lib \
  --ro-bind /bin /bin \
  --dir /tmp \
  --dir /var \
  --proc /proc \
  --dev /dev \
  --bind /data/users/{user_id} /workspace \
  --chdir /workspace \
  -- \
  {command}
```

**Security Properties:**
- Cannot see host filesystem outside binds
- No network access (unless explicitly enabled)
- Cannot escape via setuid binaries
- Process dies when parent dies

**Limitations:**
- Linux only
- Not as strong as VM isolation (V2 will use gVisor/Firecracker)
- Requires careful bind mount configuration

## Layer 2: Custom Local Sandbox (ManagedSandbox)

**Purpose:** Resource limits and concurrency control for Mastra workspace

**Problem:** Mastra's `LocalSandbox` provides basic isolation but lacks:
- Per-user concurrency limits
- Server-wide capacity management
- Resource quotas (CPU, memory, disk)

**Solution:** `ManagedSandbox` class wraps `LocalSandbox` with additional controls.

**Implementation:**

```typescript
// src/workspace/sandbox.ts
import { LocalSandbox } from '@mastra/core';

interface SandboxConfig {
  maxConcurrentPerUser: number;
  maxConcurrentGlobal: number;
  memoryLimit: string;      // e.g., '512M'
  cpuQuota: string;         // e.g., '100%'
  diskQuota: string;        // e.g., '1G'
  timeoutMs: number;        // e.g., 30000
}

export class ManagedSandbox {
  private localSandbox: LocalSandbox;
  private userCounts: Map<string, number> = new Map();
  private globalCount: number = 0;
  
  constructor(private config: SandboxConfig) {
    this.localSandbox = new LocalSandbox({
      network: false,
      timeout: config.timeoutMs,
    });
  }
  
  async execute(params: {
    command: string;
    args: string[];
    userId: string;
  }): Promise<ExecutionResult> {
    // Check concurrency limits
    if (this.globalCount >= this.config.maxConcurrentGlobal) {
      throw new Error('Server at capacity');
    }
    
    const userCount = this.userCounts.get(params.userId) || 0;
    if (userCount >= this.config.maxConcurrentPerUser) {
      throw new Error('User concurrency limit reached');
    }
    
    // Increment counters
    this.globalCount++;
    this.userCounts.set(params.userId, userCount + 1);
    
    try {
      // Wrap with systemd-run for cgroups
      const wrappedCommand = this.wrapWithSystemd(params);
      
      // Execute via LocalSandbox (which uses bwrap)
      return await this.localSandbox.execute({
        command: wrappedCommand,
        timeout: this.config.timeoutMs,
      });
    } finally {
      // Decrement counters
      this.globalCount--;
      this.userCounts.set(params.userId, userCount);
    }
  }
  
  private wrapWithSystemd(params: {
    command: string;
    args: string[];
  }): string {
    // Use systemd-run for cgroup resource limits
    // Fallback to prlimit if systemd not available
    return `
      systemd-run \
        --scope \
        --user \
        --property=MemoryMax=${this.config.memoryLimit} \
        --property=CPUQuota=${this.config.cpuQuota} \
        --property=BlockIOWeight=100 \
        -- \
        prlimit \
          --fsize=${this.config.diskQuota} \
          --nofile=1024 \
          --nproc=64 \
          -- \
          ${params.command} ${params.args.join(' ')}
    `.trim();
  }
}
```

**Resource Controls:**

| Resource | Control Mechanism | Limit |
|----------|------------------|-------|
| Memory | systemd-run MemoryMax | 512M per sandbox |
| CPU | systemd-run CPUQuota | 100% (1 core) |
| Disk | prlimit --fsize | 1GB per sandbox |
| File descriptors | prlimit --nofile | 1024 |
| Processes | prlimit --nproc | 64 |
| Execution time | LocalSandbox timeout | 30 seconds |

## Layer 3: File Sandbox Tool

**Purpose:** Agent-facing interface for file operations with path validation

**Implementation:**

```typescript
// src/mastra/tools/file-sandbox.ts
import { z } from 'zod';
import { ManagedSandbox } from '../workspace/sandbox';

const sandbox = new ManagedSandbox({
  maxConcurrentPerUser: 3,
  maxConcurrentGlobal: 20,
  memoryLimit: '512M',
  cpuQuota: '100%',
  diskQuota: '1G',
  timeoutMs: 30000,
});

export const fileSandbox = {
  name: 'fileSandbox',
  description: 'Read, write, and execute files in the user workspace',
  parameters: z.object({
    operation: z.enum(['read', 'write', 'exec', 'list', 'delete']),
    path: z.string().describe('Relative path within workspace'),
    content: z.string().optional().describe('Content for write operations'),
  }),
  
  execute: async (params, context) => {
    const userId = context.user.id;
    const workspaceRoot = `/data/users/${userId}`;
    
    // Validate and resolve path (prevent directory traversal)
    const resolvedPath = path.resolve(workspaceRoot, params.path);
    if (!resolvedPath.startsWith(workspaceRoot)) {
      throw new Error('Path traversal detected: path escapes workspace');
    }
    
    // Check if path exists for read/exec operations
    if (['read', 'exec', 'delete'].includes(params.operation)) {
      if (!fs.existsSync(resolvedPath)) {
        throw new Error(`Path does not exist: ${params.path}`);
      }
    }
    
    // Execute operation via sandbox
    switch (params.operation) {
      case 'read':
        return sandbox.execute({
          command: 'cat',
          args: [resolvedPath],
          userId,
        });
        
      case 'write':
        return sandbox.execute({
          command: 'tee',
          args: [resolvedPath],
          userId,
          stdin: params.content,
        });
        
      case 'exec':
        // Determine file type and execute appropriately
        const isScript = resolvedPath.match(/\.(sh|py|js|ts)$/);
        if (isScript) {
          return sandbox.execute({
            command: resolvedPath,
            args: [],
            userId,
          });
        }
        throw new Error('Can only execute script files');
        
      case 'list':
        return sandbox.execute({
          command: 'ls',
          args: ['-la', resolvedPath],
          userId,
        });
        
      case 'delete':
        return sandbox.execute({
          command: 'rm',
          args: ['-f', resolvedPath],
          userId,
        });
    }
  },
};
```

**Security Features:**
- Path validation prevents directory traversal (`../` attacks)
- All operations run through sandbox (layers 1+2)
- Read-before-write guards (check existence)
- Script execution only for recognized extensions

## Security Guarantees

### What is Protected

| Threat | Mitigation |
|--------|-----------|
| Agent escape from sandbox | bwrap namespaces + minimal binds |
| Unauthorized file access | Path validation + workspace isolation |
| Resource exhaustion | systemd-run cgroups + prlimit |
| API key leakage | Network blocked, only PATH exposed |
| Privilege escalation | No setuid, minimal capabilities |
| DoS via fork bombs | prlimit --nproc |
| Data exfiltration | Network blocked by default |

### Current Limitations (V1)

- No seccomp profiles (planned for V2)
- No path canonicalization (relies on string prefix check)
- Resource limits not strictly enforced (cgroups best-effort)
- Linux only

### Future Improvements (V2)

- gVisor or Firecracker microVMs for stronger isolation
- Full container isolation
- Seccomp profiles
- Resource quotas per user
- Cross-platform support

## Configuration

### Default Sandbox Config

```typescript
// src/config/sandbox.ts
export const defaultSandboxConfig: SandboxConfig = {
  maxConcurrentPerUser: 3,
  maxConcurrentGlobal: 20,
  memoryLimit: '512M',
  cpuQuota: '100%',
  diskQuota: '1G',
  timeoutMs: 30000,
};
```

### Environment Overrides

```bash
# .env
SANDBOX_MAX_CONCURRENT_PER_USER=3
SANDBOX_MAX_CONCURRENT_GLOBAL=20
SANDBOX_MEMORY_LIMIT=512M
SANDBOX_CPU_QUOTA=100%
SANDBOX_DISK_QUOTA=1G
SANDBOX_TIMEOUT_MS=30000
```

## Testing

### Sandbox Tests

```typescript
// tests/sandbox.test.ts
describe('ManagedSandbox', () => {
  it('should prevent directory traversal', async () => {
    const result = await fileSandbox.execute({
      operation: 'read',
      path: '../../../etc/passwd',
    }, { user: { id: 'user1' } });
    
    expect(result.error).toContain('Path traversal detected');
  });
  
  it('should enforce concurrency limits', async () => {
    // Start max+1 concurrent operations
    const promises = Array(4).fill(null).map(() =>
      fileSandbox.execute({
        operation: 'read',
        path: 'test.txt',
      }, { user: { id: 'user1' } })
    );
    
    const results = await Promise.allSettled(promises);
    const rejected = results.filter(r => r.status === 'rejected');
    expect(rejected.length).toBeGreaterThan(0);
  });
  
  it('should timeout long-running commands', async () => {
    const result = await fileSandbox.execute({
      operation: 'exec',
      path: 'infinite-loop.sh',
    }, { user: { id: 'user1' } });
    
    expect(result.error).toContain('timeout');
  });
});
```

---

*See [ADR 003: bwrap + prlimit for v1 Sandboxing](../../decisions/003-bwrap-sandbox-v1.md)*  
*See [Server Workspace](./workspace.md) for per-user isolation*
