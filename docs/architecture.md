# NOVA Architecture

## Scope

NOVA is a local-first foundation with stable boundaries between interfaces, runtime orchestration, domain services, security controls, and local persistence. It does not commit the core to one GUI, model provider, database, voice stack, or device mesh protocol.

## Modules

- `nova_core.config`: typed settings from YAML plus selected environment overrides.
- `nova_core.identity`: device, user, agent, service, and session identity models.
- `nova_core.security`: ordered trust levels, risk labels, and policy helpers.
- `nova_core.permissions`: capability and permission boundary with safe default-deny behavior.
- `nova_core.events`: asyncio in-process event bus.
- `nova_core.audit`: append-only JSON Lines audit records.
- `nova_core.llm`: dummy, local Ollama, optional OpenAI, `LLMService`, and local-first model routing.
- `nova_core.voice`: manual voice pipeline, replaceable STT/TTS, permission checks, audit, and events.
- `nova_core.memory`: Core Memory v2 with structured items, local JSON storage, policy, audit, and events.
- `nova_core.memory_graph`: local graph storage and recall context.
- `nova_core.agents`: managed runtime, deterministic task classification, registry, and internal orchestration.
- `nova_core.tasks`: deterministic task graph planning, DAG validation, sequential execution, and structured results.
- `nova_core.system`: allowlist-only safe command registry and executor.
- `nova_core.plugins`: local manifest-driven plugin loader, registry, permission-gated runtime, and context.
- `nova_core.state`: portable layout, snapshots, integrity checks, backup rotation, and recovery.
- `nova_core.tools`: permission-gated desktop tool registry.
- `apps.desktop`: PySide6 shell wired to `AgentRuntime`.
- `apps.local_server`: localhost-only FastAPI runtime and bundled web/control interfaces.
- `apps.desktop_shell`: React/Vite/Tauri 2 desktop shell over the local backend.
- `plugins`: local plugins, including example echo and web search.

## Runtime Flow

1. Load settings and create/load device and session identity.
2. Publish events and write audit records as capabilities execute.
3. Route permission decisions through `PermissionEngine`; unknown capabilities are denied.
4. Desktop input flows through `GUI -> DesktopRuntime/Runtime API -> AgentRuntime -> Agent`.
5. Ordinary chat flows through `PlannerAgent -> LLMService -> Provider`.
6. Manual voice flows through `VoiceAgent -> VoicePipeline -> STT -> LLMService -> TTS`.
7. Memory flows through `MemoryAgent -> MemoryService -> MemoryPolicy/PermissionEngine -> JSON Store`.
8. System commands flow through `SystemAgent -> SafeCommandExecutor -> Allowlist`.
9. Plugins flow through `PluginAgent -> PluginRuntime -> Plugin`; web access remains a plugin capability.
10. Desktop tools flow through `ToolRegistry -> PermissionEngine -> Tool`.
11. CPU-first AI flows through `LLMService -> OllamaProvider`, with health and fallback metadata.
12. Internal orchestration can flow through `TaskClassifier -> AgentRegistry -> ModelRouter -> PermissionEngine -> LLMService`.
13. Complex tasks can flow through `TaskClassifier -> TaskPlanner -> TaskGraph -> TaskExecutor -> AgentOrchestrator`.
14. Resilience flows through `StateService -> StateStore/BackupManager/RecoveryManager/StateIntegrityChecker`.

## Runtime API Node

The first runtime node runs locally on the laptop. Its identity is configured with `runtime_id`, `node_type`, and `mode`. The server binds to `127.0.0.1` by default. Remote exposure requires a separate security design and is not part of the current MVP.

## Portable State

`NOVA_HOME` is the portable state root. Runtime data can include config, memory, audit, conversations, graph data, workspace, plugins, uploads, state snapshots, and backups. These can contain personal information and are kept outside version control.

## CPU-First Local AI

Ollama is the default deployable local provider. Model selection is configuration-driven; NOVA never downloads models automatically. Dummy and optional OpenAI providers remain replaceable. Cloud and cloud fallback are disabled by default.

## Local-First Agent Orchestration

The internal orchestration layer does not connect to public agent networks or make OpenAI required. Classification and routing are deterministic and testable. Private memory tasks are local-only; high-risk tasks require confirmation; unsafe tasks are denied. Runtime status exposes available agents and routing policy without removing the compatible legacy `AgentRuntime` path.

## Task Graph Engine

```text
User request -> TaskClassifier -> TaskPlanner -> TaskGraph -> TaskExecutor
             -> AgentOrchestrator/internal agent -> TaskResult
```

- `TaskNode` is one step with stable identity, dependencies, status, risk/privacy labels, input, output, and error data.
- `TaskGraph` validates duplicate ids, missing dependencies, cycles, and deterministic topological order.
- `TaskPlanner` decomposes known request classes with rules rather than an LLM.
- `TaskExecutor` runs dependency-ready nodes sequentially and audits execution when configured.
- `TaskResult` aggregates status, outputs, errors, summary, and metadata.

The graph describes the ordered work; the orchestrator selects an internal agent/model policy for an individual node. Current limits: no parallel execution, external federation, plugin execution from nodes, or background queue.

## Core Memory v2

`MemoryItem`, `MemoryQuery`, `MemoryPolicy`, `MemoryStore`, and `MemoryService` form a permission-aware local memory system. Types include short-term, long-term, semantic, session, project, preferences, and system memory. Privacy levels are public, internal, private, and sensitive; retention policies are ephemeral, session, persistent, and archived.

Private and sensitive memory are local-only by default. Storage is JSON-only; vector search, embeddings, remote sync, and federation memory sharing are not implemented.

## State, Backup, and Recovery

`StateStore` writes snapshots through temporary files and atomic rename where supported. `BackupManager` creates and rotates lifecycle snapshots. `RecoveryManager` selects valid snapshots and repairs missing/corrupt JSON memory conservatively. `StateIntegrityChecker` validates structure and SHA-256 integrity hashes; `StateService` exposes the high-level lifecycle and health API.

Backups are local-only and currently have no encryption, remote sync, incremental backup, or distributed recovery.

## Safety Boundaries

- Cloud use is opt-in; private/sensitive memory stays local.
- Privileged work passes through capability, permission, risk, confirmation, and audit boundaries.
- Arbitrary shell is disabled; system actions are allowlist-only and use `shell=False`.
- UI components do not directly access privileged services or local stores.
- Audit metadata must not contain complete user input or secrets.
