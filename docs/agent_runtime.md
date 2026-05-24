# Agent Runtime

Phase 6 introduces a managed agent runtime.

## Flow

```text
GUI -> DesktopRuntime -> AgentRuntime -> PlannerAgent -> Selected Agent -> Service
```

## Agents

- `PlannerAgent`: rule-based routing for chat and slash commands.
- `MemoryAgent`: wraps `MemoryService`.
- `VoiceAgent`: wraps `VoicePipeline`.
- `SecurityAgent`: safe status placeholder.
- `SystemAgent`: safe status placeholder; real commands are disabled.

## Safety

Agent audit records do not store full user input. They store task type, input length, source, selected agent, success, and error category.

System commands, plugins, internet search, autonomous chains, and device mesh are intentionally out of scope for Phase 6.
