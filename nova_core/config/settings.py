"""Pydantic-backed configuration loading."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from enum import StrEnum

import yaml
from pydantic import BaseModel, Field, model_validator


class IdentitySettings(BaseModel):
    """Settings for local device identity storage."""

    device_id_path: Path = Path(".nova/device_identity.json")


class AssistantSettings(BaseModel):
    """User-facing assistant defaults."""

    name: str = "NOVA"
    language: str = "ru"


class SecuritySettings(BaseModel):
    """Security defaults for local-first operation."""

    local_only: bool = True
    require_confirmation_for_high_risk: bool = True


class LLMRoutingSettings(BaseModel):
    """Local-first model routing policy."""

    default_strategy: str = "local_first"
    allow_cloud_fallback: bool = False
    require_confirmation_for_cloud: bool = True
    private_tasks_local_only: bool = True


class LLMSettings(BaseModel):
    """LLM provider settings."""

    provider: str = "dummy"
    model: str = "nova-dummy"
    default_model: str = "nova-dummy"
    timeout_seconds: float = 60.0
    max_tokens: int = 512
    temperature: float = 0.3
    max_prompt_chars: int = 12000
    allow_cloud: bool = False
    routing: LLMRoutingSettings = Field(default_factory=LLMRoutingSettings)


class OllamaSettings(BaseModel):
    """Local Ollama settings."""

    base_url: str = "http://localhost:11434"
    model: str = "llama3.1"
    health_endpoint: str = "/api/tags"
    chat_endpoint: str = "/api/chat"
    generate_endpoint: str = "/api/generate"
    cpu_mode: bool = True


class ModelProfileSettings(BaseModel):
    provider: str
    model: str
    purpose: str


class OpenAISettings(BaseModel):
    """OpenAI settings. API keys are read from env at runtime."""

    model: str = "gpt-4o-mini"
    api_key_env: str = "OPENAI_API_KEY"


class VoiceSettings(BaseModel):
    """Voice pipeline settings."""

    enabled: bool = False
    stt_provider: str = "dummy"
    tts_provider: str = "dummy"
    wake_word_enabled: bool = False
    wake_word: str = "nova"
    input_mode: str = "manual"
    output_enabled: bool = True
    microphone_provider: str = "sounddevice"
    recording_enabled: bool = False
    recording_dir: Path = Path("./data/voice/recordings")
    recording_sample_rate: int = 16000
    recording_channels: int = 1
    max_record_seconds: int = 30
    delete_temp_recordings: bool = True
    faster_whisper: dict[str, Any] = Field(
        default_factory=lambda: {
            "model_size": "small",
            "device": "cpu",
            "compute_type": "int8",
            "language": "ru",
        }
    )
    silero: dict[str, Any] = Field(
        default_factory=lambda: {
            "language": "ru",
            "speaker": "aidar",
            "sample_rate": 48000,
            "device": "cpu",
        }
    )


class VoiceRuntimeSettings(BaseModel):
    """Backend-first voice runtime loop settings."""

    enabled: bool = True
    mode: str = "push_to_talk"
    stt_provider: str = "dummy"
    tts_provider: str = "system"
    tts_fallback_provider: str = "dummy"
    tts_fallback_enabled: bool = True
    max_audio_seconds: int = 30
    max_upload_bytes: int = 10 * 1024 * 1024
    upload_dir: Path = Path("voice/uploads")
    allowed_upload_extensions: list[str] = Field(default_factory=lambda: [".wav", ".webm", ".mp3", ".m4a", ".ogg"])
    delete_uploaded_audio: bool = True
    max_transcript_chars: int = 4000
    speak_responses: bool = True
    save_to_chat_history: bool = True
    default_source: str = "voice"


class SystemTTSSettings(BaseModel):
    """Optional local system TTS settings."""

    enabled: bool = True
    engine: str = "pyttsx3"
    voice: str | None = None
    rate: int = 180
    volume: float = 1.0
    save_audio: bool = False
    audio_dir: Path = Path("voice/audio")


class TTSSettings(BaseModel):
    """Runtime TTS provider settings."""

    system: SystemTTSSettings = Field(default_factory=SystemTTSSettings)


class WhisperCppSTTSettings(BaseModel):
    """Optional local whisper.cpp STT settings."""

    enabled: bool = True
    binary_path: Path | None = None
    model_path: Path | None = None
    threads: int = 8
    language: str = "ru"
    translate: bool = False


class STTSettings(BaseModel):
    """Runtime STT provider settings."""

    whisper_cpp: WhisperCppSTTSettings = Field(default_factory=WhisperCppSTTSettings)


class MemorySettings(BaseModel):
    """Local JSON memory settings."""

    enabled: bool = True
    storage_backend: str = "json"
    local_only_by_default: bool = True
    audit_reads: bool = True
    audit_writes: bool = True
    default_privacy_level: str = "private"
    default_retention_policy: str = "persistent"
    allow_cloud_memory_context: bool = False
    storage_path: Path = Path("./data/memory/memory.json")
    require_confirmation_for_write: bool = True
    require_confirmation_for_sensitive: bool = True
    max_item_length: int = 2000


class AgentsSettings(BaseModel):
    """Agent runtime settings."""

    enabled: bool = True
    orchestration_enabled: bool = True
    default_agent: str = "general_agent"
    default_planner: str = "planner"
    allow_system_agent: bool = False
    enabled_agents: list[str] = Field(
        default_factory=lambda: ["planner", "memory", "voice", "security", "system", "plugin"]
    )


class TaskGraphSettings(BaseModel):
    """Local deterministic task graph settings."""

    task_graph_enabled: bool = True
    deterministic_planning: bool = True
    parallel_execution: bool = False
    stop_on_failure: bool = True
    graph_enabled: bool = True
    max_nodes: int = 24

    @model_validator(mode="before")
    @classmethod
    def _sync_legacy_graph_enabled(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "task_graph_enabled" not in data and "graph_enabled" in data:
                data = {**data, "task_graph_enabled": data["graph_enabled"]}
            if "graph_enabled" not in data and "task_graph_enabled" in data:
                data = {**data, "graph_enabled": data["task_graph_enabled"]}
        return data


class StateSettings(BaseModel):
    """Local state, backup, and recovery settings."""

    enabled: bool = True
    auto_backup: bool = True
    startup_snapshot: bool = True
    shutdown_snapshot: bool = True
    max_backups: int = 10
    integrity_checks: bool = True
    recovery_enabled: bool = True
    atomic_writes: bool = True


class AllowedAppSettings(BaseModel):
    display_name: str
    command: str
    args: list[str] = Field(default_factory=list)


class AllowedUrlSettings(BaseModel):
    display_name: str
    url: str


class SystemSettings(BaseModel):
    """Safe system command settings."""

    enabled: bool = True
    allow_arbitrary_shell: bool = False
    require_confirmation_for_apps: bool = False
    require_confirmation_for_urls: bool = False
    allowed_apps: dict[str, AllowedAppSettings] = Field(
        default_factory=lambda: {
            "browser": AllowedAppSettings(
                display_name="Browser",
                command="start",
                args=["https://www.google.com"],
            ),
            "vscode": AllowedAppSettings(
                display_name="Visual Studio Code",
                command="code",
                args=[],
            ),
            "notepad": AllowedAppSettings(
                display_name="Notepad",
                command="notepad",
                args=[],
            ),
        }
    )
    allowed_urls: dict[str, AllowedUrlSettings] = Field(
        default_factory=lambda: {
            "google": AllowedUrlSettings(display_name="Google", url="https://www.google.com"),
            "github": AllowedUrlSettings(display_name="GitHub", url="https://github.com"),
        }
    )


class ToolsSettings(BaseModel):
    """Desktop tool execution settings."""

    enabled: bool = True
    allowed_directories: list[Path] = Field(default_factory=list)
    allowed_commands: dict[str, list[str]] = Field(default_factory=dict)
    require_confirmation_for_write: bool = True
    require_confirmation_for_command: bool = True


class PluginsSettings(BaseModel):
    """Local plugin system settings."""

    enabled: bool = True
    plugins_path: Path = Path("./plugins")
    allow_dynamic_import: bool = True
    allow_remote_plugins: bool = False
    require_manifest: bool = True
    disabled_plugins: list[str] = Field(default_factory=list)
    enabled_plugins: list[str] = Field(default_factory=lambda: ["example_echo", "web_search"])


class WebSettings(BaseModel):
    """Safe web plugin settings."""

    enabled: bool = True
    provider: str = "mock"
    max_results: int = 5
    timeout_seconds: int = 10
    allow_open_urls: bool = False
    allow_downloads: bool = False
    allowed_domains: list[str] = Field(default_factory=list)
    blocked_domains: list[str] = Field(default_factory=list)
    summarize_enabled: bool = True
    summarize_max_results: int = 5
    summarize_max_snippet_chars: int = 500
    summarize_include_urls: bool = True
    summarize_provider_requires_permission: bool = True


class RuntimeMode(StrEnum):
    LOCAL = "local"
    SERVER = "server"
    HYBRID = "hybrid"


class RuntimeApiSettings(BaseModel):
    """Runtime API node settings."""

    enabled: bool = False
    host: str = "127.0.0.1"
    port: int = 8000
    allow_remote: bool = False
    api_prefix: str = "/api/v1"
    mode: RuntimeMode = RuntimeMode.LOCAL
    runtime_id: str = "nova-laptop-main"
    node_type: str = "laptop"


class ServerSettings(RuntimeApiSettings):
    """Backward-compatible alias for the Phase 13 local server settings."""


class DesktopSettings(BaseModel):
    """Desktop client/runtime connection settings."""

    runtime_mode: str = "in_process"
    server_base_url: str = "http://127.0.0.1:8000"
    request_timeout_seconds: float = 30.0
    fallback_to_in_process: bool = True


class ControlPanelSettings(BaseModel):
    """Runtime control panel settings."""

    enabled: bool = True
    bind_local_only: bool = True
    expose_config: bool = True
    audit_recent_limit: int = 50


class WebClientSettings(BaseModel):
    """Local browser chat client settings."""

    enabled: bool = True
    bind_local_only: bool = True
    title: str = "NOVA Web"
    default_route: str = "/web"
    request_timeout_seconds: int = 120
    max_message_chars: int = 12000
    show_runtime_status: bool = True
    show_control_link: bool = True


class ChatHistorySettings(BaseModel):
    """File-backed web chat session history settings."""

    enabled: bool = True
    storage: str = "file"
    sessions_dir: Path = Path("conversations/sessions")
    max_sessions: int = 200
    max_messages_per_session: int = 500
    max_message_chars: int = 12000
    auto_title: bool = True


class MemoryGraphSettings(BaseModel):
    """File-backed long-term structured memory graph settings."""

    enabled: bool = True
    storage: str = "file"
    graph_dir: Path = Path("memory/graph")
    max_nodes: int = 10000
    max_edges: int = 50000
    allow_manual_write: bool = True
    allow_auto_extraction: bool = False
    allow_delete: bool = True
    archive_instead_of_delete: bool = True


class MemoryRecallSettings(BaseModel):
    """Keyword-based memory recall settings."""

    enabled: bool = True
    max_nodes: int = 5
    max_context_chars: int = 2000
    min_query_chars: int = 3
    include_types: list[str] = Field(
        default_factory=lambda: ["preference", "project", "fact", "device", "task", "concept"]
    )


class LoggingSettings(BaseModel):
    """Structured logging settings."""

    level: str = "INFO"


class AuditSettings(BaseModel):
    """Settings for append-only audit logging."""

    enabled: bool = True
    log_path: Path = Path(".nova/audit/audit.jsonl")


class AppSettings(BaseModel):
    """Top-level NOVA settings."""

    profile: str = "local"
    nova_home: Path = Path.home() / ".nova"
    portable_state_enabled: bool = True
    data_dir: Path = Path(".nova")
    assistant: AssistantSettings = Field(default_factory=AssistantSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    ollama: OllamaSettings = Field(default_factory=OllamaSettings)
    model_profiles: dict[str, ModelProfileSettings] = Field(
        default_factory=lambda: {
            "fast": ModelProfileSettings(provider="ollama", model="qwen2.5:3b", purpose="quick_tasks"),
            "balanced": ModelProfileSettings(provider="ollama", model="qwen2.5:7b-instruct", purpose="general_reasoning"),
            "coding": ModelProfileSettings(provider="ollama", model="qwen2.5-coder:7b", purpose="code_generation"),
            "fallback": ModelProfileSettings(provider="dummy", model="dummy", purpose="tests_and_offline_fallback"),
        }
    )
    openai: OpenAISettings = Field(default_factory=OpenAISettings)
    voice: VoiceSettings = Field(default_factory=VoiceSettings)
    voice_runtime: VoiceRuntimeSettings = Field(default_factory=VoiceRuntimeSettings)
    stt: STTSettings = Field(default_factory=STTSettings)
    tts: TTSSettings = Field(default_factory=TTSSettings)
    memory: MemorySettings = Field(default_factory=MemorySettings)
    agents: AgentsSettings = Field(default_factory=AgentsSettings)
    tasks: TaskGraphSettings = Field(default_factory=TaskGraphSettings)
    state: StateSettings = Field(default_factory=StateSettings)
    system: SystemSettings = Field(default_factory=SystemSettings)
    tools: ToolsSettings = Field(default_factory=ToolsSettings)
    plugins: PluginsSettings = Field(default_factory=PluginsSettings)
    web: WebSettings = Field(default_factory=WebSettings)
    runtime_api: RuntimeApiSettings = Field(default_factory=RuntimeApiSettings)
    server: ServerSettings = Field(default_factory=ServerSettings)
    desktop: DesktopSettings = Field(default_factory=DesktopSettings)
    control_panel: ControlPanelSettings = Field(default_factory=ControlPanelSettings)
    web_client: WebClientSettings = Field(default_factory=WebClientSettings)
    chat_history: ChatHistorySettings = Field(default_factory=ChatHistorySettings)
    memory_graph: MemoryGraphSettings = Field(default_factory=MemoryGraphSettings)
    memory_recall: MemoryRecallSettings = Field(default_factory=MemoryRecallSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    identity: IdentitySettings = Field(default_factory=IdentitySettings)
    audit: AuditSettings = Field(default_factory=AuditSettings)


def _default_config_path() -> Path:
    return Path(__file__).with_name("default.yaml")


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with path.open("r", encoding="utf-8") as stream:
        loaded = yaml.safe_load(stream) or {}

    if not isinstance(loaded, dict):
        raise ValueError(f"Config file must contain a mapping: {path}")

    return loaded


def _apply_env_overrides(raw: dict[str, Any]) -> dict[str, Any]:
    """Apply a tiny explicit environment layer without introducing dotenv yet."""

    merged = dict(raw)

    if value := os.getenv("NOVA_PROFILE"):
        merged["profile"] = value
    if value := os.getenv("NOVA_DATA_DIR"):
        merged["data_dir"] = value
    if value := os.getenv("NOVA_HOME"):
        merged["nova_home"] = value
    if value := os.getenv("NOVA_DEVICE_ID_PATH"):
        identity = dict(merged.get("identity") or {})
        identity["device_id_path"] = value
        merged["identity"] = identity
    if value := os.getenv("NOVA_AUDIT_LOG_PATH"):
        audit = dict(merged.get("audit") or {})
        audit["log_path"] = value
        merged["audit"] = audit
    if value := os.getenv("NOVA_AUDIT_ENABLED"):
        audit = dict(merged.get("audit") or {})
        audit["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["audit"] = audit
    if value := os.getenv("NOVA_LLM_PROVIDER"):
        llm = dict(merged.get("llm") or {})
        llm["provider"] = value
        merged["llm"] = llm
    if value := os.getenv("NOVA_LLM_ALLOW_CLOUD"):
        llm = dict(merged.get("llm") or {})
        llm["allow_cloud"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["llm"] = llm
    if value := os.getenv("NOVA_OLLAMA_BASE_URL"):
        ollama = dict(merged.get("ollama") or {})
        ollama["base_url"] = value
        merged["ollama"] = ollama
    if value := os.getenv("NOVA_OPENAI_API_KEY_ENV"):
        openai = dict(merged.get("openai") or {})
        openai["api_key_env"] = value
        merged["openai"] = openai
    if value := os.getenv("NOVA_VOICE_ENABLED"):
        voice = dict(merged.get("voice") or {})
        voice["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["voice"] = voice
    if value := os.getenv("NOVA_VOICE_OUTPUT_ENABLED"):
        voice = dict(merged.get("voice") or {})
        voice["output_enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["voice"] = voice
    if value := os.getenv("NOVA_MEMORY_ENABLED"):
        memory = dict(merged.get("memory") or {})
        memory["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["memory"] = memory
    if value := os.getenv("NOVA_VOICE_RUNTIME_ENABLED"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_MODE"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["mode"] = value
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_STT_PROVIDER"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["stt_provider"] = value
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_TTS_PROVIDER"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["tts_provider"] = value
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_TTS_FALLBACK_PROVIDER"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["tts_fallback_provider"] = value
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_TTS_FALLBACK_ENABLED"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["tts_fallback_enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_MAX_AUDIO_SECONDS"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["max_audio_seconds"] = int(value)
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_MAX_UPLOAD_BYTES"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["max_upload_bytes"] = int(value)
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_UPLOAD_DIR"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["upload_dir"] = value
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_ALLOWED_UPLOAD_EXTENSIONS"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["allowed_upload_extensions"] = [item.strip() for item in value.split(",") if item.strip()]
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_DELETE_UPLOADED_AUDIO"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["delete_uploaded_audio"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_MAX_TRANSCRIPT_CHARS"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["max_transcript_chars"] = int(value)
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_SPEAK_RESPONSES"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["speak_responses"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_SAVE_TO_CHAT_HISTORY"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["save_to_chat_history"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_VOICE_RUNTIME_DEFAULT_SOURCE"):
        voice_runtime = dict(merged.get("voice_runtime") or {})
        voice_runtime["default_source"] = value
        merged["voice_runtime"] = voice_runtime
    if value := os.getenv("NOVA_STT_WHISPER_CPP_ENABLED"):
        stt = dict(merged.get("stt") or {})
        whisper_cpp = dict(stt.get("whisper_cpp") or {})
        whisper_cpp["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        stt["whisper_cpp"] = whisper_cpp
        merged["stt"] = stt
    if (value := os.getenv("NOVA_STT_WHISPER_CPP_BINARY_PATH")) is not None:
        stt = dict(merged.get("stt") or {})
        whisper_cpp = dict(stt.get("whisper_cpp") or {})
        whisper_cpp["binary_path"] = value or None
        stt["whisper_cpp"] = whisper_cpp
        merged["stt"] = stt
    if (value := os.getenv("NOVA_STT_WHISPER_CPP_MODEL_PATH")) is not None:
        stt = dict(merged.get("stt") or {})
        whisper_cpp = dict(stt.get("whisper_cpp") or {})
        whisper_cpp["model_path"] = value or None
        stt["whisper_cpp"] = whisper_cpp
        merged["stt"] = stt
    if value := os.getenv("NOVA_STT_WHISPER_CPP_THREADS"):
        stt = dict(merged.get("stt") or {})
        whisper_cpp = dict(stt.get("whisper_cpp") or {})
        whisper_cpp["threads"] = int(value)
        stt["whisper_cpp"] = whisper_cpp
        merged["stt"] = stt
    if value := os.getenv("NOVA_STT_WHISPER_CPP_LANGUAGE"):
        stt = dict(merged.get("stt") or {})
        whisper_cpp = dict(stt.get("whisper_cpp") or {})
        whisper_cpp["language"] = value
        stt["whisper_cpp"] = whisper_cpp
        merged["stt"] = stt
    if value := os.getenv("NOVA_STT_WHISPER_CPP_TRANSLATE"):
        stt = dict(merged.get("stt") or {})
        whisper_cpp = dict(stt.get("whisper_cpp") or {})
        whisper_cpp["translate"] = value.strip().lower() in {"1", "true", "yes", "on"}
        stt["whisper_cpp"] = whisper_cpp
        merged["stt"] = stt
    if value := os.getenv("NOVA_TTS_SYSTEM_ENABLED"):
        tts = dict(merged.get("tts") or {})
        system = dict(tts.get("system") or {})
        system["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        tts["system"] = system
        merged["tts"] = tts
    if value := os.getenv("NOVA_TTS_SYSTEM_ENGINE"):
        tts = dict(merged.get("tts") or {})
        system = dict(tts.get("system") or {})
        system["engine"] = value
        tts["system"] = system
        merged["tts"] = tts
    if (value := os.getenv("NOVA_TTS_SYSTEM_VOICE")) is not None:
        tts = dict(merged.get("tts") or {})
        system = dict(tts.get("system") or {})
        system["voice"] = value or None
        tts["system"] = system
        merged["tts"] = tts
    if value := os.getenv("NOVA_TTS_SYSTEM_RATE"):
        tts = dict(merged.get("tts") or {})
        system = dict(tts.get("system") or {})
        system["rate"] = int(value)
        tts["system"] = system
        merged["tts"] = tts
    if value := os.getenv("NOVA_TTS_SYSTEM_VOLUME"):
        tts = dict(merged.get("tts") or {})
        system = dict(tts.get("system") or {})
        system["volume"] = float(value)
        tts["system"] = system
        merged["tts"] = tts
    if value := os.getenv("NOVA_TTS_SYSTEM_SAVE_AUDIO"):
        tts = dict(merged.get("tts") or {})
        system = dict(tts.get("system") or {})
        system["save_audio"] = value.strip().lower() in {"1", "true", "yes", "on"}
        tts["system"] = system
        merged["tts"] = tts
    if value := os.getenv("NOVA_TTS_SYSTEM_AUDIO_DIR"):
        tts = dict(merged.get("tts") or {})
        system = dict(tts.get("system") or {})
        system["audio_dir"] = value
        tts["system"] = system
        merged["tts"] = tts
    if value := os.getenv("NOVA_MEMORY_STORAGE_PATH"):
        memory = dict(merged.get("memory") or {})
        memory["storage_path"] = value
        merged["memory"] = memory
    if value := os.getenv("NOVA_PLUGINS_ENABLED"):
        plugins = dict(merged.get("plugins") or {})
        plugins["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["plugins"] = plugins
    if value := os.getenv("NOVA_PLUGINS_PATH"):
        plugins = dict(merged.get("plugins") or {})
        plugins["plugins_path"] = value
        merged["plugins"] = plugins
    if value := os.getenv("NOVA_SERVER_HOST"):
        runtime_api = dict(merged.get("runtime_api") or {})
        runtime_api["host"] = value
        merged["runtime_api"] = runtime_api
    if value := os.getenv("NOVA_SERVER_PORT"):
        runtime_api = dict(merged.get("runtime_api") or {})
        runtime_api["port"] = int(value)
        merged["runtime_api"] = runtime_api
    if value := os.getenv("NOVA_SERVER_ALLOW_REMOTE"):
        runtime_api = dict(merged.get("runtime_api") or {})
        runtime_api["allow_remote"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["runtime_api"] = runtime_api
    if value := os.getenv("NOVA_RUNTIME_ID"):
        runtime_api = dict(merged.get("runtime_api") or {})
        runtime_api["runtime_id"] = value
        merged["runtime_api"] = runtime_api
    if value := os.getenv("NOVA_RUNTIME_MODE"):
        runtime_api = dict(merged.get("runtime_api") or {})
        runtime_api["mode"] = value
        merged["runtime_api"] = runtime_api
    if value := os.getenv("NOVA_NODE_TYPE"):
        runtime_api = dict(merged.get("runtime_api") or {})
        runtime_api["node_type"] = value
        merged["runtime_api"] = runtime_api
    if value := os.getenv("NOVA_DESKTOP_RUNTIME_MODE"):
        desktop = dict(merged.get("desktop") or {})
        desktop["runtime_mode"] = value
        merged["desktop"] = desktop
    if value := os.getenv("NOVA_DESKTOP_SERVER_BASE_URL"):
        desktop = dict(merged.get("desktop") or {})
        desktop["server_base_url"] = value
        merged["desktop"] = desktop
    if value := os.getenv("NOVA_DESKTOP_REQUEST_TIMEOUT_SECONDS"):
        desktop = dict(merged.get("desktop") or {})
        desktop["request_timeout_seconds"] = float(value)
        merged["desktop"] = desktop
    if value := os.getenv("NOVA_DESKTOP_FALLBACK_TO_IN_PROCESS"):
        desktop = dict(merged.get("desktop") or {})
        desktop["fallback_to_in_process"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["desktop"] = desktop
    if value := os.getenv("NOVA_CONTROL_PANEL_ENABLED"):
        control_panel = dict(merged.get("control_panel") or {})
        control_panel["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["control_panel"] = control_panel
    if value := os.getenv("NOVA_CONTROL_PANEL_BIND_LOCAL_ONLY"):
        control_panel = dict(merged.get("control_panel") or {})
        control_panel["bind_local_only"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["control_panel"] = control_panel
    if value := os.getenv("NOVA_CONTROL_PANEL_EXPOSE_CONFIG"):
        control_panel = dict(merged.get("control_panel") or {})
        control_panel["expose_config"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["control_panel"] = control_panel
    if value := os.getenv("NOVA_CONTROL_PANEL_AUDIT_RECENT_LIMIT"):
        control_panel = dict(merged.get("control_panel") or {})
        control_panel["audit_recent_limit"] = int(value)
        merged["control_panel"] = control_panel
    if value := os.getenv("NOVA_WEB_CLIENT_ENABLED"):
        web_client = dict(merged.get("web_client") or {})
        web_client["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["web_client"] = web_client
    if value := os.getenv("NOVA_WEB_CLIENT_BIND_LOCAL_ONLY"):
        web_client = dict(merged.get("web_client") or {})
        web_client["bind_local_only"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["web_client"] = web_client
    if value := os.getenv("NOVA_WEB_CLIENT_TITLE"):
        web_client = dict(merged.get("web_client") or {})
        web_client["title"] = value
        merged["web_client"] = web_client
    if value := os.getenv("NOVA_WEB_CLIENT_REQUEST_TIMEOUT_SECONDS"):
        web_client = dict(merged.get("web_client") or {})
        web_client["request_timeout_seconds"] = int(value)
        merged["web_client"] = web_client
    if value := os.getenv("NOVA_WEB_CLIENT_MAX_MESSAGE_CHARS"):
        web_client = dict(merged.get("web_client") or {})
        web_client["max_message_chars"] = int(value)
        merged["web_client"] = web_client
    if value := os.getenv("NOVA_WEB_CLIENT_SHOW_RUNTIME_STATUS"):
        web_client = dict(merged.get("web_client") or {})
        web_client["show_runtime_status"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["web_client"] = web_client
    if value := os.getenv("NOVA_WEB_CLIENT_SHOW_CONTROL_LINK"):
        web_client = dict(merged.get("web_client") or {})
        web_client["show_control_link"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["web_client"] = web_client
    if value := os.getenv("NOVA_CHAT_HISTORY_ENABLED"):
        chat_history = dict(merged.get("chat_history") or {})
        chat_history["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["chat_history"] = chat_history
    if value := os.getenv("NOVA_CHAT_HISTORY_STORAGE"):
        chat_history = dict(merged.get("chat_history") or {})
        chat_history["storage"] = value
        merged["chat_history"] = chat_history
    if value := os.getenv("NOVA_CHAT_HISTORY_SESSIONS_DIR"):
        chat_history = dict(merged.get("chat_history") or {})
        chat_history["sessions_dir"] = value
        merged["chat_history"] = chat_history
    if value := os.getenv("NOVA_CHAT_HISTORY_MAX_SESSIONS"):
        chat_history = dict(merged.get("chat_history") or {})
        chat_history["max_sessions"] = int(value)
        merged["chat_history"] = chat_history
    if value := os.getenv("NOVA_CHAT_HISTORY_MAX_MESSAGES_PER_SESSION"):
        chat_history = dict(merged.get("chat_history") or {})
        chat_history["max_messages_per_session"] = int(value)
        merged["chat_history"] = chat_history
    if value := os.getenv("NOVA_CHAT_HISTORY_MAX_MESSAGE_CHARS"):
        chat_history = dict(merged.get("chat_history") or {})
        chat_history["max_message_chars"] = int(value)
        merged["chat_history"] = chat_history
    if value := os.getenv("NOVA_CHAT_HISTORY_AUTO_TITLE"):
        chat_history = dict(merged.get("chat_history") or {})
        chat_history["auto_title"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["chat_history"] = chat_history
    if value := os.getenv("NOVA_MEMORY_GRAPH_ENABLED"):
        memory_graph = dict(merged.get("memory_graph") or {})
        memory_graph["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["memory_graph"] = memory_graph
    if value := os.getenv("NOVA_MEMORY_GRAPH_STORAGE"):
        memory_graph = dict(merged.get("memory_graph") or {})
        memory_graph["storage"] = value
        merged["memory_graph"] = memory_graph
    if value := os.getenv("NOVA_MEMORY_GRAPH_GRAPH_DIR"):
        memory_graph = dict(merged.get("memory_graph") or {})
        memory_graph["graph_dir"] = value
        merged["memory_graph"] = memory_graph
    if value := os.getenv("NOVA_MEMORY_GRAPH_MAX_NODES"):
        memory_graph = dict(merged.get("memory_graph") or {})
        memory_graph["max_nodes"] = int(value)
        merged["memory_graph"] = memory_graph
    if value := os.getenv("NOVA_MEMORY_GRAPH_MAX_EDGES"):
        memory_graph = dict(merged.get("memory_graph") or {})
        memory_graph["max_edges"] = int(value)
        merged["memory_graph"] = memory_graph
    if value := os.getenv("NOVA_MEMORY_GRAPH_ALLOW_MANUAL_WRITE"):
        memory_graph = dict(merged.get("memory_graph") or {})
        memory_graph["allow_manual_write"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["memory_graph"] = memory_graph
    if value := os.getenv("NOVA_MEMORY_GRAPH_ALLOW_AUTO_EXTRACTION"):
        memory_graph = dict(merged.get("memory_graph") or {})
        memory_graph["allow_auto_extraction"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["memory_graph"] = memory_graph
    if value := os.getenv("NOVA_MEMORY_GRAPH_ALLOW_DELETE"):
        memory_graph = dict(merged.get("memory_graph") or {})
        memory_graph["allow_delete"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["memory_graph"] = memory_graph
    if value := os.getenv("NOVA_MEMORY_GRAPH_ARCHIVE_INSTEAD_OF_DELETE"):
        memory_graph = dict(merged.get("memory_graph") or {})
        memory_graph["archive_instead_of_delete"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["memory_graph"] = memory_graph
    if value := os.getenv("NOVA_MEMORY_RECALL_ENABLED"):
        memory_recall = dict(merged.get("memory_recall") or {})
        memory_recall["enabled"] = value.strip().lower() in {"1", "true", "yes", "on"}
        merged["memory_recall"] = memory_recall
    if value := os.getenv("NOVA_MEMORY_RECALL_MAX_NODES"):
        memory_recall = dict(merged.get("memory_recall") or {})
        memory_recall["max_nodes"] = int(value)
        merged["memory_recall"] = memory_recall
    if value := os.getenv("NOVA_MEMORY_RECALL_MAX_CONTEXT_CHARS"):
        memory_recall = dict(merged.get("memory_recall") or {})
        memory_recall["max_context_chars"] = int(value)
        merged["memory_recall"] = memory_recall
    if value := os.getenv("NOVA_MEMORY_RECALL_MIN_QUERY_CHARS"):
        memory_recall = dict(merged.get("memory_recall") or {})
        memory_recall["min_query_chars"] = int(value)
        merged["memory_recall"] = memory_recall
    if value := os.getenv("NOVA_MEMORY_RECALL_INCLUDE_TYPES"):
        memory_recall = dict(merged.get("memory_recall") or {})
        memory_recall["include_types"] = [item.strip() for item in value.split(",") if item.strip()]
        merged["memory_recall"] = memory_recall

    return merged


def load_settings(path: str | Path | None = None) -> AppSettings:
    """Load settings from YAML and selected NOVA_* environment variables."""

    config_path = Path(path) if path is not None else _default_config_path()
    raw = _apply_env_overrides(_read_yaml(config_path))
    settings = AppSettings.model_validate(raw)
    if not settings.portable_state_enabled:
        return settings
    home = Path(settings.nova_home).expanduser().resolve()
    return settings.model_copy(
        update={
            "nova_home": home,
            "data_dir": home,
            "identity": settings.identity.model_copy(
                update={"device_id_path": home / "config" / "device_identity.json"}
            ),
            "audit": settings.audit.model_copy(update={"log_path": home / "audit" / "audit.jsonl"}),
            "memory": settings.memory.model_copy(update={"storage_path": home / "memory" / "memory.json"}),
            "plugins": settings.plugins.model_copy(update={"plugins_path": home / "plugins"}),
            "voice": settings.voice.model_copy(update={"recording_dir": home / "workspace" / "voice_recordings"}),
            "tools": settings.tools.model_copy(update={"allowed_directories": [home / "workspace"]}),
        }
    )
