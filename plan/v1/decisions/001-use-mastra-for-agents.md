# ADR 001: Use Mastra for Agent Framework

## Status
Accepted

## Context
We need a framework for building AI agents that can:
- Execute file operations
- Run sandboxed code
- Integrate with multiple clients (web, Telegram, etc.)

Considered options:
- **Mastra** - TypeScript-native, good sandboxing support, active development
- **LangChain** - Popular, but heavy and complex
- **Build from scratch** - Full control, but high effort

## Decision
Use Mastra as our agent framework.

## Consequences

**Pros:**
- TypeScript-first matches our stack
- Built-in sandboxing primitives
- Good documentation
- Active community

**Cons:**
- Newer framework (some risk)
- May need to contribute upstream
- Limited third-party integrations

## Notes
Can revisit if Mastra doesn't meet needs in 6 months.
