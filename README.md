# NOVA

NOVA is a local-first personal AI assistant foundation for Windows.

Project context for contributors and Codex is maintained in `AGENTS.md` and `docs/CURRENT_STATE.md`. Architecture and durable decisions are summarized in `docs/architecture.md` and `docs/DECISIONS.md`. Runtime data and personal context are intentionally excluded from Git; GitHub synchronizes source code and project documentation only.

Implemented phases:

- Phase 0: config, identity/session, event bus, audit logging.
- Phase 1: capabilities, permissions, risk classifier, confirmation flow.
- Phase 2: PySide6 desktop GUI, tray, chat input/history/status.
- Phase 3: LLM providers and `LLMService`.
- Phase 4: manual voice pipeline with dummy STT/TTS.
- Phase 5: local JSON memory MVP.
- Phase 6: agent runtime with planner, memory, voice, security, and system agents.
- Phase 7: safe allowlist-only system commands.
- Phase 34: local-first model router and internal agent orchestration MVP.
- Phase 35: completed separately.
- Phase 36: deterministic Task Graph Engine MVP.
- Phase 37: structured Core Memory v2.
- Phase 38: local State / Backup / Recovery layer.

## Quick Start

```powershell
python -m pip install -e ".[dev,server]"
python -m pytest
python main.py
```

## Windows Quick Start

Use the Windows bootstrap scripts to check the local toolchain and launch the backend plus Tauri desktop shell in separate PowerShell windows:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/windows/check_environment.ps1
powershell -ExecutionPolicy Bypass -File scripts/windows/start_nova_dev.ps1
```

The scripts do not install Python, Node.js, Rust, or external binaries. Install missing tools manually, then rerun the environment check.

To launch parts separately:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/windows/start_backend.ps1
powershell -ExecutionPolicy Bypass -File scripts/windows/start_desktop_dev.ps1
```

`start_backend.ps1` activates `.venv` or `venv` when present, sets `NOVA_HOME` to the local `.nova` directory if it is not already set, and runs:

```powershell
python -m apps.local_server.main
```

## Desktop MVP

```powershell
python -m apps.desktop.main
```

## Tauri Desktop Shell

Phase 29 adds a long-term Tauri 2 + React desktop shell in `apps/desktop_shell`.
It connects to the existing local NOVA API at `http://127.0.0.1:8000` and keeps privileged actions in the backend.
Phase 30 integrates Dashboard, Runtime, Voice, Chat, Event Stream, and Settings with live local API data plus stable offline fallback.

```powershell
cd apps/desktop_shell
npm install
npm run tauri dev
```

## Desktop Production Build

To build the Windows desktop executable and installer:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/windows/build_desktop.ps1
```

Expected outputs:

```text
apps/desktop_shell/src-tauri/target/release/NOVA.exe
apps/desktop_shell/src-tauri/target/release/bundle/nsis/
```

Rust/Cargo, Node.js/npm, and the Tauri Windows build prerequisites are required. The production app remains a desktop shell over the local backend; it does not install or start the NOVA backend service.

## Voice Runtime TTS

Phase 26 adds optional local system text-to-speech through `pyttsx3`.
It is not a required dependency; NOVA falls back to dummy TTS when fallback is enabled.

```powershell
python -m pip install pyttsx3
$env:NOVA_VOICE_RUNTIME_TTS_PROVIDER="system"
$env:NOVA_VOICE_RUNTIME_TTS_FALLBACK_ENABLED="true"
```

If `pyttsx3` or an audio device is unavailable, `/voice/push-to-talk` still returns safely with dummy fallback metadata.

## Voice Runtime STT

Phase 27 adds optional local `whisper.cpp` speech-to-text for file/bytes based push-to-talk.
It is still explicit and manual: no wake word, no browser microphone capture, and no background listening.

```powershell
$env:NOVA_VOICE_RUNTIME_STT_PROVIDER="whisper_cpp"
$env:NOVA_STT_WHISPER_CPP_BINARY_PATH="C:/tools/whisper.cpp/main.exe"
$env:NOVA_STT_WHISPER_CPP_MODEL_PATH="C:/models/ggml-small.bin"
$env:NOVA_STT_WHISPER_CPP_LANGUAGE="ru"
```

For MVP, `/voice/push-to-talk` can accept an `audio_path` that points to an existing local audio file.

## Browser Push-to-Talk

Phase 28 adds manual browser microphone recording in `/web` with `MediaRecorder`.
Recording starts only after pressing `Start recording`, stops with `Stop and send`, and uploads a temporary audio blob to `/voice/push-to-talk` as `multipart/form-data`.

Safety defaults:

- no wake word
- no background recording
- no streaming audio
- upload limit: 10 MB
- temporary audio is deleted after processing
- supported upload extensions: `.wav`, `.webm`, `.mp3`, `.m4a`, `.ogg`

Desktop input flows through:

```text
GUI -> DesktopRuntime -> AgentRuntime -> Agent
```

Supported chat commands:

```text
ordinary text
/remember Я работаю над проектом NOVA
/recall
/recall NOVA
/forget memory_xxx
/voice test привет
/security status
/system status
/system list
/system open app notepad
/system open app vscode
/system open url google
/system open url github
```

## Safe System Commands

System commands are allowlist-only. Arbitrary shell is disabled:

```yaml
system:
  enabled: true
  allow_arbitrary_shell: false
```

Allowed command types:

- `status`
- `list`
- `app`
- `url`

Apps use `subprocess.Popen([...], shell=False)` with command and args from config only. URLs use `webbrowser.open()` with URLs from config only. User-provided shell strings are never executed.

## Agent Runtime

The runtime includes:

- `PlannerAgent`: rule-based routing.
- `MemoryAgent`: wraps `MemoryService`.
- `VoiceAgent`: wraps `VoicePipeline`.
- `SecurityAgent`: safe status placeholder.
- `SystemAgent`: wraps `SafeCommandExecutor`.

Agent audit logs never store full user input; they store task type, input length, source, selected agent, success, and error category.

## Local-First Model Routing

Phase 34 adds an internal orchestration layer for future multi-agent work without joining any external agent network.

- `TaskClassifier` deterministically classifies user input as chat, code, memory, file analysis, research, voice, security-sensitive, high-risk, or unknown.
- `AgentRegistry` stores internal `AgentManifest` entries such as `general_agent`, `coder_agent`, `memory_agent`, `research_agent`, `file_agent`, `voice_agent`, and `security_agent`.
- `ModelRouter` chooses a provider and policy decision from task type, privacy, risk, and fallback settings.
- `AgentOrchestrator` connects classifier, registry, router, permission checks, optional `LLMService`, and audit logging.

The default strategy is `local_first`. Cloud fallback is disabled by default, OpenAI is optional, and private memory tasks route to local-only providers. High-risk tasks require confirmation; unsafe tasks are denied.

## Task Graph Engine

Phase 36 adds the internal deterministic Task Graph Engine in `nova_core.tasks`.

- `TaskNode` describes one executable step with status, risk/privacy labels, dependencies, inputs, outputs, and errors.
- `TaskGraph` stores an inspectable DAG, validates unique ids, missing dependencies, cycles, and deterministic execution order.
- `TaskPlanner` decomposes known request classes with rules only: simple chat, code/debug, file/document analysis, finance/expense analysis, memory tasks, device control, security-sensitive tasks, and unknown requests.
- `TaskExecutor` executes ready nodes sequentially through a custom handler, optional `AgentOrchestrator`, or safe local structured output when no orchestrator exists.
- `TaskResult` aggregates graph outputs, errors, status, summary, and metadata.

The graph answers "what steps are required"; `AgentOrchestrator` answers "which internal agent/model path should handle a step." LLM planning is intentionally not used yet, so planning is repeatable, testable, and safe for local-first core behavior.

Current limits: no parallel execution, no external agent federation, no plugin execution from task nodes, and no background task queue.

## Core Memory v2

Phase 37 upgrades memory into a structured, permission-aware local system.

- Memory types: `short_term`, `long_term`, `semantic`, `session`, `project`, `user_preferences`, and `system`.
- Privacy levels: `public`, `internal`, `private`, and `sensitive`.
- Retention policies: `ephemeral`, `session`, `persistent`, and `archived`.
- `MemoryStore` remains JSON-only and local under the configured NOVA memory path.
- `MemoryService` enforces `MemoryPolicy`, can call `PermissionEngine`, audits reads/writes when configured, and exposes remember, recall, get, update, delete, archive, and cloud-safety checks.

Private and sensitive memory are local-only by default. They are not sent to OpenAI or other cloud providers unless a future explicit permission path is added and enabled. This keeps local-first memory safe while preparing NOVA for stronger backup, recovery, and agent workflows.

Current limits: JSON backend only, no vector database, no embeddings, no remote sync, and no federation memory sharing.

## State / Backup / Recovery

Phase 38 adds a local resilience layer in `nova_core.state`.

- `RuntimeStateSnapshot` captures runtime version, memory summary, active tasks, config summary, metadata, snapshot type, and integrity hash.
- `StateStore` persists snapshots under `NOVA_HOME/state` with temp-file plus atomic rename writes.
- `BackupManager` creates manual, automatic, startup, shutdown, and pre-recovery snapshots and rotates old backups.
- `RecoveryManager` skips corrupt snapshots, restores the latest valid snapshot, and can repair missing or corrupt JSON memory files conservatively.
- `StateIntegrityChecker` validates JSON files, required snapshot fields, and sha256 integrity hashes.
- `StateService` provides the high-level snapshot, restore, recover, health, runtime summary, startup, and shutdown hooks.

Backups are local-only by design. NOVA does not upload state, memory, or recovery metadata to cloud providers, which keeps crash recovery aligned with the local-first privacy boundary.

Current limits: JSON backend only, no remote sync, no incremental backups, no encryption yet, and no distributed recovery.

## Current Limits

No arbitrary shell, unsafe file delete/write commands, software installation, autonomous background task queues, external agent federation, vector memory, semantic search, cloud memory sync, distributed recovery, or device mesh yet.
