"""Runtime Control Panel service layer."""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Any

import jsonlines

from apps.local_server.services.runtime_service import RuntimeService


SECRET_MARKERS = ("key", "token", "secret", "password", "credential", "api_key")
EXPLICIT_SECRET_KEYS = {
    "SECRET_KEY",
    "API_KEY",
    "TOKEN",
    "PASSWORD",
    "OPENAI_API_KEY",
    "TELEGRAM_BOT_TOKEN",
}


class ControlPanelDisabledError(RuntimeError):
    """Raised when the Runtime Control Panel is disabled."""


class ControlConfigExposureDisabledError(RuntimeError):
    """Raised when safe config exposure is disabled."""


class ControlPanelService:
    def __init__(self, runtime_service: RuntimeService) -> None:
        self.runtime_service = runtime_service
        self.runtime = runtime_service.runtime

    def _ensure_enabled(self) -> None:
        if not self.runtime.settings.control_panel.enabled:
            raise ControlPanelDisabledError("Runtime Control Panel is disabled.")

    async def overview(self) -> dict[str, Any]:
        self._ensure_enabled()
        status = await self.runtime_service.status()
        audit_writable = self._audit_writable(self.runtime.audit_logger.path)
        chat_history = self._chat_history_status()
        memory_graph = self._memory_graph_status()
        voice_runtime = self._voice_runtime_status()
        return {
            "runtime": {
                "status": "running",
                "mode": status.mode,
                "nova_home": status.nova_home,
                "runtime_id": status.runtime_id,
                "node_type": status.node_type,
            },
            "llm": {
                "provider": status.llm.provider,
                "model": status.llm.model,
                "available": status.llm.available,
                "cpu_mode": status.llm.cpu_mode,
                "base_url": status.llm.base_url,
                "error": status.llm.error,
            },
            "desktop": {
                "runtime_mode": self.runtime.settings.desktop.runtime_mode,
                "server_base_url": self.runtime.settings.desktop.server_base_url,
                "fallback_to_in_process": self.runtime.settings.desktop.fallback_to_in_process,
            },
            "security": {
                "permission_engine": "enabled",
                "audit_logger": "enabled" if self.runtime.audit_logger.enabled else "disabled",
            },
            "storage": {
                "nova_home_available": Path(self.runtime.settings.nova_home).exists(),
                "audit_writable": audit_writable,
            },
            "chat_history": chat_history,
            "memory_graph": memory_graph,
            "voice_runtime": voice_runtime,
        }

    def safe_config(self) -> dict[str, Any]:
        self._ensure_enabled()
        if not self.runtime.settings.control_panel.expose_config:
            raise ControlConfigExposureDisabledError("Control config exposure is disabled")
        settings = self.runtime.settings
        return self._redact(
            {
                "llm": settings.llm.model_dump(mode="json"),
                "ollama": settings.ollama.model_dump(mode="json"),
                "desktop": settings.desktop.model_dump(mode="json"),
                "server": settings.runtime_api.model_dump(mode="json"),
                "openai": settings.openai.model_dump(mode="json"),
                "control_panel": settings.control_panel.model_dump(mode="json"),
                "voice_runtime": settings.voice_runtime.model_dump(mode="json"),
            }
        )

    def capabilities(self) -> list[dict[str, Any]]:
        self._ensure_enabled()
        return [
            {
                "name": str(definition.name),
                "risk": str(definition.risk_level),
                "enabled": True,
                "description": definition.description,
            }
            for definition in sorted(
                self.runtime.permission_engine.registry.all(),
                key=lambda item: str(item.name),
            )
        ]

    def tools(self) -> list[dict[str, Any]]:
        self._ensure_enabled()
        registry = self.runtime.tool_registry
        if registry is None:
            return []
        tools = []
        for tool in sorted(registry.list_tools(), key=lambda item: item.name):
            category = "desktop" if str(tool.capability).startswith("tool.") else "runtime"
            tools.append(
                {
                    "name": tool.name,
                    "description": tool.description,
                    "category": category,
                    "enabled": True,
                    "risk": str(tool.risk_level),
                    "capability": str(tool.capability),
                }
            )
        return tools

    def recent_audit(self, limit: int | None = None) -> list[dict[str, Any]]:
        self._ensure_enabled()
        configured_limit = self.runtime.settings.control_panel.audit_recent_limit
        requested_limit = max(1, min(int(limit or configured_limit), 200))
        path = self.runtime.audit_logger.path
        if not path.exists():
            return []
        records: deque[dict[str, Any]] = deque(maxlen=requested_limit)
        try:
            with jsonlines.open(path) as reader:
                for record in reader:
                    if isinstance(record, dict):
                        records.append(self._audit_summary(record))
        except Exception:
            return []
        return list(records)

    async def full_health(self) -> dict[str, Any]:
        self._ensure_enabled()
        status = await self.runtime_service.status()
        audit_writable = self._audit_writable(self.runtime.audit_logger.path)
        tools_count = len(self.runtime.tool_registry.list_tools()) if self.runtime.tool_registry is not None else 0
        chat_history_status = self._chat_history_status()
        chat_sessions_dir = Path(chat_history_status.get("sessions_dir") or "")
        chat_sessions_dir_available = chat_sessions_dir.exists()
        chat_sessions_dir_writable = self._directory_writable(chat_sessions_dir)
        memory_graph_status = self._memory_graph_status()
        memory_graph_dir = Path(memory_graph_status.get("graph_dir") or "")
        memory_graph_dir_available = memory_graph_dir.exists()
        memory_graph_dir_writable = self._directory_writable(memory_graph_dir)
        memory_graph_nodes_readable = self._memory_graph_file_readable("nodes")
        memory_graph_edges_readable = self._memory_graph_file_readable("edges")
        voice_runtime_status = self._voice_runtime_status()
        capabilities_count = len(self.runtime.permission_engine.registry.all())
        checks = {
            "server_running": {"ok": True},
            "runtime_initialized": {"ok": self.runtime.agent_runtime is not None},
            "config_loaded": {"ok": self.runtime.settings is not None},
            "nova_home_available": {"ok": Path(self.runtime.settings.nova_home).exists()},
            "audit_writable": {"ok": audit_writable},
            "llm_provider_configured": {
                "ok": bool(status.llm.provider and status.llm.model),
                "provider": status.llm.provider,
                "model": status.llm.model,
            },
            "ollama_reachable": {
                "ok": status.llm.available if status.llm.provider == "ollama" else True,
                "error": status.llm.error,
            },
            "tools_registry_loaded": {"ok": tools_count > 0, "count": tools_count},
            "capability_registry_loaded": {"ok": capabilities_count > 0, "count": capabilities_count},
            "chat_history_enabled": {"ok": bool(chat_history_status.get("enabled"))},
            "chat_sessions_dir_available": {"ok": chat_sessions_dir_available, "path": str(chat_sessions_dir)},
            "chat_sessions_dir_writable": {"ok": chat_sessions_dir_writable},
            "memory_graph_enabled": {"ok": bool(memory_graph_status.get("enabled"))},
            "memory_graph_dir_available": {"ok": memory_graph_dir_available, "path": str(memory_graph_dir)},
            "memory_graph_dir_writable": {"ok": memory_graph_dir_writable},
            "memory_graph_nodes_readable": {"ok": memory_graph_nodes_readable},
            "memory_graph_edges_readable": {"ok": memory_graph_edges_readable},
            "voice_runtime_enabled": {"ok": bool(voice_runtime_status.get("enabled"))},
            "voice_stt_provider_configured": {"ok": bool(voice_runtime_status.get("stt_provider")), "provider": voice_runtime_status.get("stt_provider")},
            "voice_tts_provider_configured": {"ok": bool(voice_runtime_status.get("tts_provider")), "provider": voice_runtime_status.get("tts_provider")},
            "voice_runtime_status_available": {"ok": bool(voice_runtime_status.get("state")), "state": voice_runtime_status.get("state")},
            "stt_provider_configured": {"ok": bool(voice_runtime_status.get("stt_provider")), "provider": voice_runtime_status.get("stt_provider")},
            "stt_whisper_cpp_configured": {
                "ok": self.runtime.settings.voice_runtime.stt_provider not in {"whisper_cpp", "whisper-cpp"}
                or (
                    self.runtime.settings.stt.whisper_cpp.binary_path is not None
                    and self.runtime.settings.stt.whisper_cpp.model_path is not None
                ),
                "enabled": self.runtime.settings.stt.whisper_cpp.enabled,
                "language": self.runtime.settings.stt.whisper_cpp.language,
                "threads": self.runtime.settings.stt.whisper_cpp.threads,
            },
            "tts_provider_configured": {"ok": bool(voice_runtime_status.get("tts_provider")), "provider": voice_runtime_status.get("tts_provider")},
            "tts_fallback_configured": {
                "ok": (not self.runtime.settings.voice_runtime.tts_fallback_enabled)
                or bool(self.runtime.settings.voice_runtime.tts_fallback_provider),
                "enabled": self.runtime.settings.voice_runtime.tts_fallback_enabled,
                "provider": self.runtime.settings.voice_runtime.tts_fallback_provider,
            },
            "tts_system_enabled": {"ok": bool(self.runtime.settings.tts.system.enabled)},
            "tts_system_engine_configured": {"ok": bool(self.runtime.settings.tts.system.engine), "engine": self.runtime.settings.tts.system.engine},
        }
        critical_checks = [
            checks["server_running"]["ok"],
            checks["runtime_initialized"]["ok"],
            checks["config_loaded"]["ok"],
            checks["nova_home_available"]["ok"],
            checks["audit_writable"]["ok"],
            checks["capability_registry_loaded"]["ok"],
        ]
        if not all(critical_checks):
            overall = "unhealthy"
        elif any(check.get("ok") is False for check in checks.values()):
            overall = "degraded"
        else:
            overall = "healthy"
        return {
            "status": overall,
            "checks": checks,
            "tools_registered": tools_count,
            "capabilities_registered": capabilities_count,
        }

    def _audit_summary(self, record: dict[str, Any]) -> dict[str, Any]:
        details = record.get("details") if isinstance(record.get("details"), dict) else {}
        return {
            "timestamp": record.get("timestamp"),
            "event_type": record.get("action"),
            "identity": details.get("source") or record.get("actor_id"),
            "capability": details.get("capability"),
            "decision": record.get("decision"),
            "metadata": {
                "risk_level": record.get("risk_level"),
                "runtime_id": details.get("runtime_id"),
            },
        }

    def _audit_writable(self, path: Path) -> bool:
        if not self.runtime.audit_logger.enabled:
            return False
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8"):
                pass
        except OSError:
            return False
        return True

    def _directory_writable(self, path: Path) -> bool:
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".write_probe"
            probe.write_text("", encoding="utf-8")
            probe.unlink(missing_ok=True)
        except OSError:
            return False
        return True

    def _chat_history_status(self) -> dict[str, Any]:
        service = self.runtime.chat_history_service
        if service is None:
            return {
                "enabled": False,
                "storage": self.runtime.settings.chat_history.storage,
                "sessions_dir": str(Path(self.runtime.settings.nova_home) / self.runtime.settings.chat_history.sessions_dir),
                "sessions_count": 0,
            }
        return service.status()

    def _memory_graph_status(self) -> dict[str, Any]:
        service = self.runtime.memory_graph_service
        if service is None:
            return {
                "enabled": False,
                "storage": self.runtime.settings.memory_graph.storage,
                "nodes_count": 0,
                "edges_count": 0,
                "archived_nodes_count": 0,
                "archived_edges_count": 0,
                "graph_dir": str(Path(self.runtime.settings.nova_home) / self.runtime.settings.memory_graph.graph_dir),
            }
        return service.stats()

    def _voice_runtime_status(self) -> dict[str, Any]:
        runtime = self.runtime.voice_runtime
        if runtime is None:
            return {
                "enabled": False,
                "mode": self.runtime.settings.voice_runtime.mode,
                "state": "unavailable",
                "stt_provider": self.runtime.settings.voice_runtime.stt_provider,
                "tts_provider": self.runtime.settings.voice_runtime.tts_provider,
                "tts_fallback_enabled": self.runtime.settings.voice_runtime.tts_fallback_enabled,
                "tts_fallback_provider": self.runtime.settings.voice_runtime.tts_fallback_provider,
                "tts_system_enabled": self.runtime.settings.tts.system.enabled,
                "tts_system_engine": self.runtime.settings.tts.system.engine,
                "stt_whisper_cpp_enabled": self.runtime.settings.stt.whisper_cpp.enabled,
                "stt_whisper_cpp_language": self.runtime.settings.stt.whisper_cpp.language,
                "stt_whisper_cpp_threads": self.runtime.settings.stt.whisper_cpp.threads,
            }
        status = runtime.status_dict()
        status["tts_fallback_enabled"] = self.runtime.settings.voice_runtime.tts_fallback_enabled
        status["tts_fallback_provider"] = self.runtime.settings.voice_runtime.tts_fallback_provider
        status["tts_system_enabled"] = self.runtime.settings.tts.system.enabled
        status["tts_system_engine"] = self.runtime.settings.tts.system.engine
        status["stt_whisper_cpp_enabled"] = self.runtime.settings.stt.whisper_cpp.enabled
        status["stt_whisper_cpp_language"] = self.runtime.settings.stt.whisper_cpp.language
        status["stt_whisper_cpp_threads"] = self.runtime.settings.stt.whisper_cpp.threads
        return status

    def _memory_graph_file_readable(self, kind: str) -> bool:
        service = self.runtime.memory_graph_service
        if service is None:
            return False
        try:
            if kind == "nodes":
                service.storage.load_nodes()
            elif kind == "edges":
                service.storage.load_edges()
            else:
                return False
        except Exception:
            return False
        return True

    def _redact(self, value: Any, key: str = "") -> Any:
        if key.upper() in EXPLICIT_SECRET_KEYS or any(marker in key.lower() for marker in SECRET_MARKERS):
            return "***"
        if isinstance(value, dict):
            return {item_key: self._redact(item_value, item_key) for item_key, item_value in value.items()}
        if isinstance(value, list):
            return [self._redact(item, key) for item in value]
        return value
