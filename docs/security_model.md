# Security Model

## Trust Levels

Trust is represented as an ordered enum:

- `UNKNOWN`: no identity or authority established.
- `EXTERNAL`: external service or weakly trusted integration.
- `LIMITED`: internal agent or constrained actor.
- `TRUSTED`: trusted local user or device context.
- `ROOT`: high-privilege local administrative context.
- `BLOCKED`: explicitly blocked actor. This level never satisfies permission requirements.

Higher trust levels satisfy lower requirements through `TrustLevel.allows(required)`.

## Risk Levels

Risk labels are descriptive markers for policy and audit:

- `LOW`
- `MEDIUM`
- `HIGH`
- `CRITICAL`

Phase 0 does not enforce the full Phase 1 policy model yet. It provides a minimal permission engine that denies unknown capabilities, requires confirmation for high or critical risk, and audits permission decisions when an audit logger is attached.

## Audit Principles

Audit records are append-only JSON Lines entries. They include `event_id`, `timestamp`, `session_id`, `actor_id`, `device_id`, `agent_id`, `action`, `risk_level`, `decision`, and structured `details`.
