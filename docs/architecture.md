# NOVA Architecture

## Phase 0 Scope

Phase 0 is the local foundation layer. It defines stable module boundaries without committing the project to a GUI toolkit, model provider, API server, database, voice stack, or device mesh protocol.

## Modules

- `nova_core.config`: loads typed settings from YAML plus selected environment overrides.
- `nova_core.identity`: owns device, user, agent, service, and session identity models.
- `nova_core.security`: defines ordered trust levels, risk labels, and policy helpers.
- `nova_core.permissions`: reserves the capability and permission boundary with safe default-deny behavior.
- `nova_core.events`: provides a small asyncio in-process event bus.
- `nova_core.audit`: writes append-only JSON Lines audit records.
- `nova_core.llm`: provider layer for dummy, local Ollama, optional OpenAI, and the `LLMService` orchestration path.
- `nova_core.voice`: manual voice pipeline with dummy STT/TTS, `VoiceState`, permission checks, audit, and events.
- `nova_core.memory`: local JSON memory store, governance, service, permission checks, audit, and events.
- `nova_core.agents`: managed agent runtime with rule-based planner and service-wrapper agents.
- `nova_core.system`: allowlist-only safe command registry and executor.
- `nova_core.plugins`: local manifest-driven plugin loader, registry, permission-gated runtime, and safe plugin context.
- `nova_core.state`: portable `NOVA_HOME` layout for memory, audit, config, workspace, plugins, backups, and future vector store.
- `nova_core.tools`: permission-gated desktop tool registry and first local tools.
- `apps.desktop`: PySide6 desktop shell wired to `AgentRuntime`.
- `apps.local_server`: optional FastAPI Runtime API node wired to `AgentRuntime`; localhost-only today, server/hybrid-ready by design.
- `plugins`: local plugin directory. Phase 8 includes `example_echo`; Phase 9 adds `web_search`.

## Runtime Flow

1. Load settings.
2. Load or create device identity.
3. Start a local session.
4. Publish events and write audit records as capabilities execute.
5. Permission checks can be routed through the Phase 0 `PermissionEngine`, which denies unknown capabilities and audits decisions.
6. Desktop input flows through `GUI -> DesktopRuntime -> AgentRuntime -> Agent`.
7. Ordinary chat flows through `PlannerAgent -> LLMService -> Provider`.
8. Manual voice flows through `PlannerAgent -> VoiceAgent -> VoicePipeline -> STT -> LLMService -> TTS`.
9. Manual real-provider voice commands flow through `PlannerAgent -> VoiceAgent -> STT/TTS provider`.
10. Manual microphone recording flows through `PlannerAgent -> VoiceAgent -> MicrophoneRecorder -> temporary WAV -> VoicePipeline`.
11. Memory commands flow through `PlannerAgent -> MemoryAgent -> MemoryService -> JSON Store`.
12. System commands flow through `PlannerAgent -> SystemAgent -> SafeCommandExecutor -> Allowlist`.
13. Plugin commands flow through `PlannerAgent -> PluginAgent -> PluginRuntime -> Plugin`.
14. Web search flows through `PlannerAgent -> PluginAgent -> PluginRuntime -> WebSearchPlugin -> Provider`.
15. Web summarization flows through `WebSearchPlugin -> Provider -> LLMService`, with limited titles/snippets/URLs context.
16. Runtime API chat flows through `Runtime API Node -> RuntimeService -> AgentRuntime -> Agent`, with local-only bind by default.
17. Portable state lives under `NOVA_HOME`, allowing laptop progress to be copied to a future server node.
18. Desktop tools run through `ToolRegistry -> PermissionEngine -> Tool`, with audit for every call.
19. CPU-first local AI flows through `LLMService -> OllamaProvider`, with health checks, model profiles, latency metadata, and local fallback behavior.

Later phases can attach voice, UI, tools, local model runtimes, and multi-agent services to these contracts.

## Runtime API Node

The first Runtime API node runs in `local` mode on the laptop. Its node identity is configured with `runtime_id`, `node_type`, and `mode`. The MVP binds only to `127.0.0.1`, but the service boundary is intentionally shaped for later server and hybrid nodes.

## Portable State

`NOVA_HOME` is the portable state root. The default runtime layout is `config`, `memory`, `audit`, `vector_store`, `workspace`, `plugins`, and `backups`. This keeps user progress outside the source tree and prepares later laptop-to-server migration.

## CPU-First Local AI Runtime

The default deployable local LLM runtime is Ollama in CPU mode. Model choice is configuration-driven through `llm.default_model` and `model_profiles`; NOVA never downloads models automatically. Provider failures return safe errors and are surfaced in Runtime API status.
