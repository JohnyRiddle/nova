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

## Confirmation

`ConfirmationFlow` separates policy from user confirmation. Phase 1 includes a deterministic provider for tests and a simple CLI provider for later command flows. The desktop confirmation dialog belongs to a later GUI phase.
