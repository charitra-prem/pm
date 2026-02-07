# Server - Mastra Setup

**Purpose:** Agent configuration, tools, and providers

---

## Overview

Mastra is the agent framework that powers Prem App's AI capabilities. It provides agent orchestration, tool management, memory, and streaming.

## Architecture

```
src/mastra/
├── index.ts              # Mastra instance configuration
├── agents/               # Agent definitions
│   └── prem-agent.ts     # Main Prem assistant
├── tools/                # Tool implementations
│   ├── file-sandbox.ts   # File operations
│   ├── chronograph.ts    # Background jobs
│   ├── web-search.ts     # Web search
│   ├── gmail.ts          # Email
│   ├── slack.ts          # Slack
│   ├── calendar.ts       # Calendar
│   └── skills.ts         # Document generation
└── providers/
    └── anthropic.ts      # Claude configuration
```

## Mastra Instance

### Configuration

```typescript
// src/mastra/index.ts
import { Mastra } from '@mastra/core';
import { premAgent } from './agents/prem-agent';
import { fileSandbox } from './tools/file-sandbox';
import { webSearch } from './tools/web-search';
import { gmail } from './tools/gmail';
import { slack } from './tools/slack';
import { calendar } from './tools/calendar';
import { chronograph } from './tools/chronograph';
import { skills } from './tools/skills';

export const mastra = new Mastra({
  agents: {
    prem: premAgent,
  },
  tools: {
    fileSandbox,
    webSearch,
    gmail,
    slack,
    calendar,
    chronograph,
    ...skills,
  },
  // Memory configuration
  memory: {
    type: 'sqlite',
    connectionString: process.env.DATABASE_URL,
  },
  // Logging
  logger: {
    level: process.env.LOG_LEVEL || 'info',
  },
});
```

## Agent Definition

### Prem Agent

```typescript
// src/mastra/agents/prem-agent.ts
import { Agent } from '@mastra/core';
import { anthropic } from '../providers/anthropic';

export const premAgent = new Agent({
  name: 'Prem Assistant',
  
  instructions: `
    You are Prem Assistant, a helpful AI that helps users with various tasks.
    
    Capabilities:
    - File operations (read, write, execute)
    - Web search
    - Email (Gmail)
    - Slack messaging
    - Calendar management
    - Document creation (PPTX, XLSX, PDF, DOCX)
    
    Guidelines:
    - Always confirm destructive actions
    - Explain what you're doing
    - Ask for clarification when needed
    - Use tools when appropriate
  `,
  
  model: anthropic('claude-3-5-sonnet-20241022'),
  
  tools: [
    'fileSandbox',
    'webSearch',
    'gmail',
    'slack',
    'calendar',
    'chronograph',
    'createPPTX',
    'createXLSX',
    'createPDF',
    'createDOCX',
  ],
  
  // Memory configuration
  memory: {
    enabled: true,
    maxMessages: 100,
  },
});
```

## Tools

### File Sandbox Tool

```typescript
// src/mastra/tools/file-sandbox.ts
import { z } from 'zod';
import { ManagedSandbox } from '../../workspace/sandbox';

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
  
  description: `
    Read, write, execute, and manage files in the user's workspace.
    Operations are sandboxed for security.
  `,
  
  parameters: z.object({
    operation: z.enum(['read', 'write', 'exec', 'list', 'delete'])
      .describe('The file operation to perform'),
    
    path: z.string()
      .describe('Relative path within the workspace'),
    
    content: z.string().optional()
      .describe('Content for write operations'),
    
    args: z.array(z.string()).optional()
      .describe('Arguments for exec operations'),
  }),
  
  execute: async (params, context) => {
    const userId = context.user.id;
    const workspaceRoot = `/data/users/${userId}`;
    
    // Validate path (prevent directory traversal)
    const resolvedPath = path.resolve(workspaceRoot, params.path);
    if (!resolvedPath.startsWith(workspaceRoot)) {
      throw new Error('Path traversal detected');
    }
    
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
        return sandbox.execute({
          command: resolvedPath,
          args: params.args || [],
          userId,
        });
        
      case 'list':
        return sandbox.execute({
          command: 'ls',
          args: ['-la', resolvedPath],
          userId,
        });
        
      case 'delete':
        return sandbox.execute({
          command: 'rm',
          args: ['-rf', resolvedPath],
          userId,
        });
    }
  },
};
```

### Web Search Tool

```typescript
// src/mastra/tools/web-search.ts
import { z } from 'zod';

export const webSearch = {
  name: 'webSearch',
  
  description: 'Search the web for information',
  
  parameters: z.object({
    query: z.string().describe('Search query'),
    numResults: z.number().optional().default(5)
      .describe('Number of results to return'),
  }),
  
  execute: async (params) => {
    // Use search API (e.g., Serper, Bing, Google Custom Search)
    const results = await searchAPI.search({
      query: params.query,
      num: params.numResults,
    });
    
    return {
      results: results.map(r => ({
        title: r.title,
        url: r.url,
        snippet: r.snippet,
      })),
    };
  },
};
```

### Gmail Tool

```typescript
// src/mastra/tools/gmail.ts
import { z } from 'zod';

export const gmail = {
  name: 'gmail',
  
  description: 'Send and read emails via Gmail',
  
  parameters: z.object({
    action: z.enum(['send', 'read', 'search'])
      .describe('Gmail action to perform'),
    
    to: z.string().optional()
      .describe('Recipient email (for send)'),
    
    subject: z.string().optional()
      .describe('Email subject (for send)'),
    
    body: z.string().optional()
      .describe('Email body (for send)'),
    
    query: z.string().optional()
      .describe('Search query (for search)'),
    
    maxResults: z.number().optional().default(10)
      .describe('Max results (for read/search)'),
  }),
  
  execute: async (params, context) => {
    const userId = context.user.id;
    
    // Get OAuth token for user
    const token = await getUserOAuthToken(userId, 'gmail');
    
    switch (params.action) {
      case 'send':
        return sendEmail(token, {
          to: params.to,
          subject: params.subject,
          body: params.body,
        });
        
      case 'read':
        return readEmails(token, {
          maxResults: params.maxResults,
        });
        
      case 'search':
        return searchEmails(token, {
          query: params.query,
          maxResults: params.maxResults,
        });
    }
  },
};
```

### Skills (Document Generation)

```typescript
// src/mastra/tools/skills.ts
import { z } from 'zod';

export const createPPTX = {
  name: 'createPPTX',
  
  description: 'Create a PowerPoint presentation',
  
  parameters: z.object({
    title: z.string(),
    slides: z.array(z.object({
      title: z.string(),
      content: z.array(z.string()),
    })),
    outputPath: z.string(),
  }),
  
  execute: async (params, context) => {
    const userId = context.user.id;
    const outputPath = `/data/users/${userId}/${params.outputPath}`;
    
    // Use pptxgenjs or similar library
    const pptx = new PptxGenJS();
    
    params.slides.forEach(slide => {
      const s = pptx.addSlide();
      s.addText(slide.title, { x: 0.5, y: 0.5, fontSize: 24 });
      slide.content.forEach((line, i) => {
        s.addText(line, { x: 0.5, y: 1.5 + i * 0.5, fontSize: 14 });
      });
    });
    
    await pptx.writeFile({ fileName: outputPath });
    
    return { path: params.outputPath, created: true };
  },
};

export const skills = {
  createPPTX,
  createXLSX: { /* ... */ },
  createPDF: { /* ... */ },
  createDOCX: { /* ... */ },
};
```

## Providers

### Anthropic (Claude)

```typescript
// src/mastra/providers/anthropic.ts
import { createAnthropic } from '@ai-sdk/anthropic';

const anthropicClient = createAnthropic({
  apiKey: process.env.ANTHROPIC_API_KEY,
});

export const anthropic = anthropicClient;
```

## Tool Registry

Tools are automatically registered with Mastra and available to agents:

```typescript
// Agent uses tools by name
const response = await mastra.agents.prem.generate({
  messages: [{ role: 'user', content: 'Search for AI news' }],
  tools: ['webSearch'], // Explicit tool selection
});

// Or let agent choose
const response = await mastra.agents.prem.generate({
  messages: [{ role: 'user', content: 'Create a presentation about AI' }],
  // Agent decides which tools to use
});
```

## Adding New Tools

1. Create tool file in `src/mastra/tools/`
2. Define name, description, parameters (Zod schema)
3. Implement execute function
4. Export and register in `src/mastra/index.ts`

```typescript
// src/mastra/tools/my-tool.ts
export const myTool = {
  name: 'myTool',
  description: 'What this tool does',
  parameters: z.object({
    param: z.string(),
  }),
  execute: async (params, context) => {
    // Implementation
    return result;
  },
};
```

---

*See [Server Overview](./README.md) for server architecture*  
*See [API Routes](./api-routes.md) for endpoint documentation*  
*See [Sandboxing](./sandboxing.md) for tool security*
