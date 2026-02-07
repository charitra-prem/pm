# Server - Workspace

**Purpose:** Per-user isolation, SQLite management, and storage

---

## Overview

Each user has an isolated workspace containing their files, databases, and artifacts. This ensures data privacy and simplifies multi-tenancy.

## Workspace Structure

```
/data/users/{user_id}/
├── files/                      # User workspace files
│   ├── documents/
│   ├── spreadsheets/
│   ├── uploads/
│   └── ...
├── artifacts/                  # Agent-generated outputs
│   ├── report-2026-02-07.pptx
│   ├── analysis-2026-02-07.xlsx
│   └── summary-2026-02-07.pdf
├── settings.db                 # SQLite - user preferences
├── memory.db                   # SQLite - chat history
└── tasks.db                    # SQLite - task list
```

## Workspace Manager

### Implementation

```typescript
// src/workspace/manager.ts
import path from 'path';
import fs from 'fs/promises';

export class WorkspaceManager {
  private basePath: string;
  
  constructor() {
    this.basePath = process.env.WORKSPACE_BASE || '/data/users';
  }
  
  getUserPath(userId: string): string {
    // Sanitize user ID to prevent path traversal
    const sanitized = userId.replace(/[^a-zA-Z0-9_-]/g, '');
    return path.join(this.basePath, sanitized);
  }
  
  async ensureUserWorkspace(userId: string): Promise<void> {
    const userPath = this.getUserPath(userId);
    
    // Create directories
    await fs.mkdir(path.join(userPath, 'files'), { recursive: true });
    await fs.mkdir(path.join(userPath, 'artifacts'), { recursive: true });
    
    // Initialize databases
    await this.initializeDatabases(userId);
  }
  
  async initializeDatabases(userId: string): Promise<void> {
    const userPath = this.getUserPath(userId);
    
    // Settings database
    const settingsDb = path.join(userPath, 'settings.db');
    if (!await fileExists(settingsDb)) {
      await initializeSettingsDb(settingsDb);
    }
    
    // Memory database
    const memoryDb = path.join(userPath, 'memory.db');
    if (!await fileExists(memoryDb)) {
      await initializeMemoryDb(memoryDb);
    }
    
    // Tasks database
    const tasksDb = path.join(userPath, 'tasks.db');
    if (!await fileExists(tasksDb)) {
      await initializeTasksDb(tasksDb);
    }
  }
  
  validatePath(userId: string, requestedPath: string): string {
    const userPath = this.getUserPath(userId);
    const resolvedPath = path.resolve(userPath, requestedPath);
    
    // Ensure path is within user's workspace
    if (!resolvedPath.startsWith(userPath)) {
      throw new Error('Path traversal detected');
    }
    
    return resolvedPath;
  }
}

async function fileExists(path: string): Promise<boolean> {
  try {
    await fs.access(path);
    return true;
  } catch {
    return false;
  }
}
```

## SQLite Management

### Database Initialization

```typescript
// src/workspace/sqlite.ts
import Database from 'better-sqlite3';

export function initializeSettingsDb(dbPath: string): void {
  const db = new Database(dbPath);
  
  db.exec(`
    CREATE TABLE IF NOT EXISTS settings (
      key TEXT PRIMARY KEY,
      value TEXT NOT NULL,
      updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    
    -- Default settings
    INSERT OR IGNORE INTO settings (key, value) VALUES
      ('theme', 'system'),
      ('notifications', 'true'),
      ('language', 'en'),
      ('timezone', 'UTC');
  `);
  
  db.close();
}

export function initializeMemoryDb(dbPath: string): void {
  const db = new Database(dbPath);
  
  db.exec(`
    CREATE TABLE IF NOT EXISTS conversations (
      id TEXT PRIMARY KEY,
      title TEXT,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
      updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    
    CREATE TABLE IF NOT EXISTS messages (
      id TEXT PRIMARY KEY,
      conversation_id TEXT NOT NULL,
      role TEXT NOT NULL,
      content TEXT NOT NULL,
      metadata TEXT,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY (conversation_id) REFERENCES conversations(id)
    );
    
    CREATE INDEX IF NOT EXISTS idx_messages_conversation 
      ON messages(conversation_id);
  `);
  
  db.close();
}

export function initializeTasksDb(dbPath: string): void {
  const db = new Database(dbPath);
  
  db.exec(`
    CREATE TABLE IF NOT EXISTS tasks (
      id TEXT PRIMARY KEY,
      title TEXT NOT NULL,
      description TEXT,
      status TEXT DEFAULT 'pending',
      priority TEXT DEFAULT 'normal',
      due_date DATETIME,
      completed_at DATETIME,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
      updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    
    CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
    CREATE INDEX IF NOT EXISTS idx_tasks_due_date ON tasks(due_date);
  `);
  
  db.close();
}
```

### Database Access

```typescript
// src/workspace/sqlite.ts
import Database from 'better-sqlite3';

export class UserDatabase {
  private dbs: Map<string, Database> = new Map();
  
  getSettingsDb(userId: string): Database {
    return this.getDb(userId, 'settings');
  }
  
  getMemoryDb(userId: string): Database {
    return this.getDb(userId, 'memory');
  }
  
  getTasksDb(userId: string): Database {
    return this.getDb(userId, 'tasks');
  }
  
  private getDb(userId: string, type: string): Database {
    const key = `${userId}:${type}`;
    
    if (!this.dbs.has(key)) {
      const dbPath = `/data/users/${userId}/${type}.db`;
      const db = new Database(dbPath);
      
      // Enable WAL mode for better concurrency
      db.pragma('journal_mode = WAL');
      
      this.dbs.set(key, db);
    }
    
    return this.dbs.get(key)!;
  }
  
  closeAll(): void {
    for (const db of this.dbs.values()) {
      db.close();
    }
    this.dbs.clear();
  }
}

export const userDb = new UserDatabase();
```

## Storage Client

### S3-Compatible Storage

```typescript
// src/workspace/storage.ts
import { S3Client, PutObjectCommand, GetObjectCommand } from '@aws-sdk/client-s3';
import { getSignedUrl } from '@aws-sdk/s3-request-presigner';

export class StorageClient {
  private client: S3Client;
  private bucket: string;
  
  constructor() {
    this.client = new S3Client({
      endpoint: process.env.STORAGE_ENDPOINT,
      region: process.env.STORAGE_REGION || 'auto',
      credentials: {
        accessKeyId: process.env.STORAGE_ACCESS_KEY!,
        secretAccessKey: process.env.STORAGE_SECRET_KEY!,
      },
    });
    this.bucket = process.env.STORAGE_BUCKET!;
  }
  
  async uploadFile(
    userId: string,
    path: string,
    data: Buffer,
    contentType: string
  ): Promise<void> {
    const key = `users/${userId}/${path}`;
    
    await this.client.send(new PutObjectCommand({
      Bucket: this.bucket,
      Key: key,
      Body: data,
      ContentType: contentType,
    }));
  }
  
  async getFile(userId: string, path: string): Promise<Buffer> {
    const key = `users/${userId}/${path}`;
    
    const response = await this.client.send(new GetObjectCommand({
      Bucket: this.bucket,
      Key: key,
    }));
    
    return Buffer.from(await response.Body!.transformToByteArray());
  }
  
  async getSignedDownloadUrl(
    userId: string,
    path: string,
    expiresIn: number = 3600
  ): Promise<string> {
    const key = `users/${userId}/${path}`;
    
    const command = new GetObjectCommand({
      Bucket: this.bucket,
      Key: key,
    });
    
    return getSignedUrl(this.client, command, { expiresIn });
  }
}

export const storage = new StorageClient();
```

## Usage in API Routes

### File Upload

```typescript
// src/api/routes/files.ts
import { workspaceManager } from '../../workspace/manager';
import { storage } from '../../workspace/storage';

app.post('/files/upload', async (c) => {
  const userId = c.get('user').id;
  const formData = await c.req.formData();
  
  const file = formData.get('file') as File;
  const path = formData.get('path') as string;
  
  // Validate path
  const validatedPath = workspaceManager.validatePath(userId, path);
  
  // Upload to storage
  const buffer = Buffer.from(await file.arrayBuffer());
  await storage.uploadFile(
    userId,
    path,
    buffer,
    file.type
  );
  
  return c.json({
    data: {
      name: file.name,
      path,
      size: file.size,
      uploadedAt: new Date().toISOString(),
    },
  });
});
```

### Settings Access

```typescript
// src/api/routes/settings.ts
import { userDb } from '../../workspace/sqlite';

app.get('/settings', async (c) => {
  const userId = c.get('user').id;
  const db = userDb.getSettingsDb(userId);
  
  const settings = db.prepare('SELECT key, value FROM settings').all();
  
  const settingsObject = settings.reduce((acc, row) => {
    acc[row.key] = row.value;
    return acc;
  }, {});
  
  return c.json({ data: settingsObject });
});

app.put('/settings', async (c) => {
  const userId = c.get('user').id;
  const updates = await c.req.json();
  const db = userDb.getSettingsDb(userId);
  
  const stmt = db.prepare(`
    INSERT INTO settings (key, value)
    VALUES (?, ?)
    ON CONFLICT(key) DO UPDATE SET
      value = excluded.value,
      updated_at = CURRENT_TIMESTAMP
  `);
  
  for (const [key, value] of Object.entries(updates)) {
    stmt.run(key, String(value));
  }
  
  return c.json({ data: updates });
});
```

## Quotas and Limits

### Disk Quotas

```typescript
// src/workspace/quotas.ts
import { workspaceManager } from './manager';

const QUOTAS = {
  maxWorkspaceSize: 1024 * 1024 * 1024, // 1 GB
  maxFileSize: 100 * 1024 * 1024,       // 100 MB
  maxFiles: 10000,
};

export async function checkQuota(
  userId: string,
  additionalBytes: number
): Promise<void> {
  const userPath = workspaceManager.getUserPath(userId);
  
  // Calculate current usage
  const usage = await calculateDirectorySize(userPath);
  
  if (usage + additionalBytes > QUOTAS.maxWorkspaceSize) {
    throw new Error('Disk quota exceeded');
  }
}

async function calculateDirectorySize(dirPath: string): Promise<number> {
  // Implementation using fs.readdir and fs.stat
  // ...
}
```

## Security

### Path Validation

Always validate paths to prevent directory traversal:

```typescript
// Bad - vulnerable to traversal
const fullPath = `/data/users/${userId}/${userInput}`;

// Good - validates path
const fullPath = workspaceManager.validatePath(userId, userInput);
```

### Database Security

- Each user has separate databases (isolation)
- WAL mode for concurrency
- Parameterized queries (prevent SQL injection)
- Regular backups

---

*See [Server Overview](./README.md) for server architecture*  
*See [Sandboxing](./sandboxing.md) for execution security*
