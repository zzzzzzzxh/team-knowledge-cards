## DeepSeek Harness development client

Use `/knowledge-use` or `/knowledge-distill` when the skill plugin and user invocation are enabled. Check for conflicting host commands. Automatic selection also needs model invocation enabled. If skill content was already injected, use that copy. This integration is for developers and leaves training sandboxes unchanged.

Use the current session and any authorized, enabled memory service. If the host exposes session queries, `ctx.sessionQuery.readSurface(id)` gives the effective context and `ctx.sessionQuery.readSession(id)` can verify raw events in the selected session. Otherwise use a selected export. Distinguish a training task from a developer instruction, and deduplicate compacted or streamed events. Never browse session directories or bypass disabled memory.
