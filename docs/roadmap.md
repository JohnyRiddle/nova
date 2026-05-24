# Roadmap

## Phase 0: Foundation

- Repository structure.
- Typed configuration.
- Device identity and session layer.
- Trust and risk primitives.
- Async event bus.
- JSON Lines audit logging.
- Baseline tests.

## Phase 1: Permission & Capability System

- Capability registry hardening.
- Full permission engine.
- Risk classifier.
- Confirmation flow.

## Phase 2: Desktop GUI MVP

- Desktop GUI.
- Tray mode.

## Phase 3: LLM Provider Layer

- Dummy provider.
- Local Ollama provider.
- Optional OpenAI provider.
- LLM service with permission, audit, and events.

## Phase 4: Voice Pipeline MVP

- STT interface.
- TTS interface.
- Modular voice pipeline.

## Phase 5: Memory MVP

- JSON memory store.
- Memory governance.
- Memory service and GUI commands.

## Phase 6: Agent Runtime

- Base agent runtime.
- Rule-based planner agent.
- Service-wrapper agents.

## Phase 7: Safe System Commands MVP

- Allowlisted command registry.
- Safe Windows control adapter.

## Phase 8: Plugin System MVP

- Manifest-driven local plugins.
- Plugin registry and loader.
- Permission-gated plugin runtime.
- Example echo plugin.

## Phase 9: Web Access MVP as Plugin

- Safe web access implemented as a plugin, not as core logic.
- Permission, audit, and events through the plugin runtime.
- Mock search provider by default for deterministic local development and tests.

## Phase 10: Web Result Summarization

- Optional LLM summarization of web plugin results.
- Keep source URLs visible.
- Continue to avoid browser automation, downloads, login sessions, and autonomous browsing.

## Phase 11: Real Local STT/TTS Adapters

- Add replaceable faster-whisper STT adapter.
- Add replaceable local TTS adapter.
- Keep voice permissions, audit, and events in the existing VoicePipeline.

## Phase 12: Manual Microphone Capture MVP

- Add explicit push-to-record/manual microphone capture.
- Save temporary audio file and route it through `/voice stt`.
- No wake word, always-listening mode, or biometrics.

## Phase 13: Server Runtime API MVP

- Add a local Runtime API node for desktop and future companion clients.
- Keep permission, audit, session identity, and plugin routing as the control plane.
- Do not expose remote access in the MVP.
- Preserve future support for server and hybrid runtime modes.

## Phase 14: Desktop Server Client Adapter

## Phase 14: Portable State + Desktop Tool System MVP

- Introduce portable `NOVA_HOME` state root.
- Keep memory, audit, workspace, plugins, and backups outside the source tree.
- Add permission-gated desktop tools for files, browser, apps, and restricted commands.

## Phase 15: Desktop Server Client Adapter

## Phase 15: CPU-First Local AI Runtime + Ollama Integration

- Make Ollama the default local runtime provider in deployable config.
- Add CPU-oriented guardrails, health checks, and model profiles.
- Keep dummy/OpenAI providers compatible as replaceable runtime components.

## Phase 16: Desktop Server Client Adapter

- Let the desktop GUI optionally talk to the Runtime API node instead of in-process runtime.
- Keep direct in-process mode available for offline/simple launches.
- Add client-side error handling and local-only runtime discovery.
