# ADR 006: gVisor/Firecracker for v2 Sandboxing

## Status
Proposed

## Context

Current V1 sandboxing uses bwrap (bubblewrap) which provides:
- Process isolation via Linux namespaces
- Network blocking
- Filesystem restrictions

However, bwrap has limitations:
- Not as strong as VM-level isolation
- Linux only
- Requires careful configuration
- Potential escape vectors

For V2, we want stronger isolation guarantees for enterprise customers.

Considered options:
- **gVisor** - User-space kernel, stronger isolation, Google-backed
- **Firecracker** - AWS microVMs, fast startup, VM-level isolation
- **Kata Containers** - Lightweight VMs, OCI compatible
- **Keep bwrap** - Simpler, but less isolation

## Decision

Proposed for V2: Use gVisor or Firecracker for stronger sandboxing.

## Evaluation Criteria

| Criteria | gVisor | Firecracker | Kata |
|----------|--------|-------------|------|
| Isolation strength | High (user-space kernel) | Very High (microVM) | High (lightweight VM) |
| Startup time | Fast (~100ms) | Very fast (~125ms) | Medium (~1s) |
| Memory overhead | Low (~15MB) | Very low (~5MB) | Medium (~128MB) |
| Complexity | Medium | Medium | Medium |
| Compatibility | Good | Good | Good |
| Maturity | High | High | Medium |

## Recommendation

**Firecracker** for V2 if:
- Running on AWS (native integration)
- Need fastest startup
- Want smallest overhead

**gVisor** for V2 if:
- Multi-cloud deployment
- Want user-space kernel features
- Easier debugging

## Consequences

**Pros:**
- Much stronger isolation than bwrap
- VM-level security boundaries
- Better protection against kernel exploits
- Suitable for enterprise security requirements

**Cons:**
- More complex to operate
- Higher resource usage (though minimal)
- Additional learning curve
- May require host kernel changes

## Migration Path

1. Maintain bwrap for V1
2. Research and prototype gVisor/Firecracker
3. Add as optional backend in V2
4. Default to new sandbox for new deployments
5. Gradually migrate existing users

## Notes

- bwrap remains acceptable for V1 scale
- This is a future-proofing decision
- Can support both simultaneously during transition
- Enterprise customers may require this for compliance

## Related

- [ADR 003: bwrap + prlimit for v1 Sandboxing](./003-bwrap-sandbox-v1.md)
- [Sandboxing Architecture](../../dev/server/sandboxing.md)
