# Permissions

Phase 1 implements the permission boundary for NOVA. Real actions must pass through this layer before command execution, memory access, web access, or future plugin automation.

## Capabilities

Capabilities are centralized in `nova_core.permissions.capabilities`.

The default registry includes:

- `voice.listen`
- `voice.speak`
- `llm.query`
- `system.open_app`
- `system.run_command`
- `system.read_file`
- `system.write_file`
- `system.delete_file`
- `web.search`
- `memory.read`
- `memory.write`

Each capability has a default risk level, description, and optional `private_memory` marker.

## Decisions

The engine returns:

- `ALLOW`
- `DENY`
- `REQUIRE_CONFIRMATION`

## Rules

- Unknown capabilities are denied by default.
- Blocked identities are denied.
- Agents can be checked against their declared capability set.
- External services cannot access private memory capabilities.
- High and critical risk actions require confirmation.
- Critical actions always require confirmation, including when a caller tries to pass a lower risk.
- Every permission check can be audited.
- Confirmation approvals and denials can be audited.

## Model Routing Boundary

The local-first `ModelRouter` and `AgentOrchestrator` use the permission layer before privileged or high-risk actions proceed. OpenAI/cloud generation remains optional and is disabled by default. Private memory tasks are routed local-only and must not be sent to external providers.

High-risk orchestration decisions return `REQUIRE_CONFIRMATION`; unsafe tasks are denied before provider execution.

## Core Memory Boundary

Core Memory v2 routes all high-level memory operations through `MemoryService`.

- `MemoryPolicy` decides whether an item can be read, written, sent to cloud context, archived, or deleted.
- `PermissionEngine` can still evaluate `memory.read`, `memory.write`, and `memory.delete` when a user session is present.
- Memory reads and writes are auditable; audit records store ids, types, privacy levels, retention policies, lengths, and tags counts, not full memory content.
- `private` and `sensitive` memory are local-only by default.
- Cloud providers must not receive private or sensitive memory unless a future explicit permission path enables that behavior.

Memory types are `short_term`, `long_term`, `semantic`, `session`, `project`, `user_preferences`, and `system`. Retention policies are `ephemeral`, `session`, `persistent`, and `archived`.

## State And Backup Boundary

State snapshots and backups remain local-only. They can include memory summaries, config summaries, task metadata, and recovery diagnostics, so they must not be uploaded to cloud providers by default.

The Phase 38 state layer uses atomic local JSON writes and audit records for snapshot, restore, recovery, and rotation operations when an audit logger is available. It does not add encryption, remote backup, distributed state sync, or background workers yet.

## Task Graph Execution

Task graphs do not bypass permissions. Phase 36 only adds deterministic planning and dependency-aware execution. When a graph node calls `AgentOrchestrator`, the same local routing and permission checks still apply before any provider or privileged capability is used.

## Confirmation

`ConfirmationFlow` separates policy from user confirmation. Phase 1 includes a deterministic provider for tests and a simple CLI provider for later command flows. The desktop confirmation dialog belongs to a later GUI phase.
