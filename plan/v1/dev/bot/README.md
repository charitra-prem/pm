# Telegram Bot

**Repository:** Part of premAI-io/prem-agents  
**Location:** `apps/bot/`  
**Technology:** Node.js + grammY/telegraf

---

## Overview

The Telegram bot provides an alternative interface for users to interact with AI agents. It relays messages from Telegram to the agent server and streams responses back to users.

## Architecture

```
apps/bot/
├── src/
│   ├── index.ts              # Bot entry point
│   ├── env.ts                # Environment validation
│   ├── bot.ts                # grammY/telegraf setup
│   ├── handlers/
│   │   ├── message.ts        # Message handler
│   │   └── commands.ts       # Command handlers
│   └── relay/
│       ├── agent-client.ts   # HTTP client to server
│       └── stream-to-message.ts  # SSE → Telegram chunks
├── Dockerfile
├── package.json
└── .env.sample
```

## Key Technologies

- **gramMY** or **telegraf** - Telegram Bot API framework
- **Node.js 22** - Runtime
- **SSE** - Server-Sent Events for streaming

## Bot Configuration

### Environment Variables

```bash
# Telegram
TELEGRAM_BOT_TOKEN=your-bot-token-from-botfather

# Agent Server
AGENT_SERVER_URL=http://server:8787
AGENT_SERVER_API_KEY=optional-api-key

# Bot Settings
BOT_MAX_MESSAGE_LENGTH=4096
BOT_STREAMING_CHUNK_SIZE=100
```

### Bot Setup with BotFather

1. Message [@BotFather](https://t.me/botfather) on Telegram
2. Send `/newbot` command
3. Follow prompts to create bot
4. Copy the bot token to `.env`
5. (Optional) Set bot commands with `/setcommands`

## Message Flow

```
User sends message on Telegram
        │
        ▼
Telegram Bot API (webhook or polling)
        │
        ▼
Bot receives update
        │
        ▼
Bot extracts message text and user ID
        │
        ▼
Bot calls Agent Server API
        │
        ▼
Agent Server processes with Mastra agent
        │
        ▼
Response streamed via SSE
        │
        ▼
Bot receives chunks and sends to Telegram
        │
        ▼
User sees response on Telegram
```

## Implementation

### Bot Setup

```typescript
// src/bot.ts
import { Bot } from 'grammy';
import { env } from './env';

export const bot = new Bot(env.TELEGRAM_BOT_TOKEN);

// Error handling
bot.catch((err) => {
  console.error('Bot error:', err);
});
```

### Command Handlers

```typescript
// src/handlers/commands.ts
import { bot } from '../bot';

bot.command('start', async (ctx) => {
  await ctx.reply(
    'Welcome to Prem App! 👋\n\n' +
    'I can help you with various tasks. Just send me a message!\n\n' +
    'Commands:\n' +
    '/help - Show help\n' +
    '/status - Check bot status'
  );
});

bot.command('help', async (ctx) => {
  await ctx.reply(
    'How to use:\n\n' +
    '1. Send me any message\n' +
    '2. I\'ll process it with AI\n' +
    '3. You\'ll get a response\n\n' +
    'Note: File uploads are not supported in Telegram yet.'
  );
});

bot.command('status', async (ctx) => {
  // Check agent server health
  const health = await checkAgentServerHealth();
  await ctx.reply(
    `Bot Status: ✅ Online\n` +
    `Agent Server: ${health.ok ? '✅' : '❌'} ${health.status}\n` +
    `Version: 1.0.0`
  );
});
```

### Message Handler

```typescript
// src/handlers/message.ts
import { bot } from '../bot';
import { relayToAgent } from '../relay/agent-client';

bot.on('message:text', async (ctx) => {
  const userId = ctx.from?.id.toString();
  const messageText = ctx.message.text;
  
  if (!userId) {
    await ctx.reply('Error: Could not identify user');
    return;
  }
  
  // Show "typing" indicator
  await ctx.replyWithChatAction('typing');
  
  try {
    // Relay to agent server
    const response = await relayToAgent({
      userId,
      message: messageText,
      onChunk: async (chunk) => {
        // For non-streaming, collect all chunks
        // For streaming, send as they arrive
      },
    });
    
    // Send response (respecting Telegram message limits)
    const MAX_LENGTH = 4096;
    if (response.length <= MAX_LENGTH) {
      await ctx.reply(response, { parse_mode: 'Markdown' });
    } else {
      // Split into multiple messages
      const chunks = response.match(new RegExp(`.{1,${MAX_LENGTH}}`, 'g')) || [];
      for (const chunk of chunks) {
        await ctx.reply(chunk, { parse_mode: 'Markdown' });
      }
    }
  } catch (error) {
    console.error('Error processing message:', error);
    await ctx.reply('Sorry, I encountered an error processing your message.');
  }
});
```

### Agent Client

```typescript
// src/relay/agent-client.ts
import { env } from '../env';

interface RelayParams {
  userId: string;
  message: string;
  onChunk?: (chunk: string) => Promise<void>;
}

export async function relayToAgent({
  userId,
  message,
  onChunk,
}: RelayParams): Promise<string> {
  const response = await fetch(`${env.AGENT_SERVER_URL}/agent/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${await getUserToken(userId)}`,
    },
    body: JSON.stringify({
      message,
      threadId: await getOrCreateThread(userId),
    }),
  });
  
  if (!response.ok) {
    throw new Error(`Agent server error: ${response.status}`);
  }
  
  // Handle SSE streaming
  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error('No response body');
  }
  
  let fullResponse = '';
  
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    
    const chunk = new TextDecoder().decode(value);
    fullResponse += chunk;
    
    if (onChunk) {
      await onChunk(chunk);
    }
  }
  
  return fullResponse;
}

async function getUserToken(userId: string): Promise<string> {
  // Map Telegram user ID to Prem App auth token
  // This requires a mapping table or OAuth flow
  // For now, use a service account or JWT
  return generateServiceToken(userId);
}

async function getOrCreateThread(userId: string): Promise<string> {
  // Get or create a thread for this Telegram user
  // Store mapping in SQLite or Redis
  return threadId;
}
```

## Deployment

### Docker

```dockerfile
# Dockerfile
FROM node:22-slim

WORKDIR /app

COPY package.json pnpm-lock.yaml ./
RUN npm install -g pnpm && pnpm install --frozen-lockfile

COPY . .
RUN pnpm build

CMD ["node", "dist/index.js"]
```

### Docker Compose

```yaml
# infra/docker/docker-compose.yaml
services:
  bot:
    image: ghcr.io/prem-ai/prem-bot:${TAG:-latest}
    env_file: .env.bot
    environment:
      - AGENT_SERVER_URL=http://server:8787
    depends_on:
      server:
        condition: service_healthy
    restart: unless-stopped
```

### Webhook vs Polling

**Polling (Development):**
```typescript
// Simple, works behind NAT
bot.start();
```

**Webhook (Production):**
```typescript
// Requires public HTTPS endpoint
const webhookUrl = 'https://api.prem.app/bot/webhook';
await bot.api.setWebhook(webhookUrl);

// Express server to receive webhooks
app.post('/bot/webhook', (req, res) => {
  bot.handleUpdate(req.body);
  res.sendStatus(200);
});
```

## Limitations

- No file uploads (Telegram bot API limitations)
- No rich UI components (buttons work, but limited)
- Message length limit (4096 characters)
- Rate limits from Telegram

## Future Enhancements

- Inline keyboards for quick actions
- File upload support (when agent server supports it)
- Voice message support
- Multi-language support

---

*See [Agent Server](../server/) for backend API*  
*See [Infrastructure](../../infrastructure/) for deployment*
