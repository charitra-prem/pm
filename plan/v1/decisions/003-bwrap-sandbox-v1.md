# ADR 003: bwrap + prlimit for v1 Sandboxing

## Status
Accepted

## Context
Need sandboxing for agent code execution. Requirements:
- Network isolation
- Resource limits (CPU, memory, disk)
- File system restrictions
- Low overhead

Considered options:
- **bwrap + prlimit** - Lightweight, battle-tested, easy to implement
- **gVisor** - Stronger isolation, higher overhead
- **Firecracker** - VM-level isolation, more complex
- **Docker** - Convenient, but escape risks

## Decision
Use bwrap (bubblewrap) + prlimit for v1 sandboxing.

## Consequences

**Pros:**
- Lightweight and fast
- Battle-tested (used by Flatpak)
- Easy to understand and debug
- Good resource control via prlimit

**Cons:**
- Not as strong as VM isolation
- Requires careful configuration
- Linux-only

## Notes
Plan to upgrade to gVisor or Firecracker in v2 for stronger isolation.
