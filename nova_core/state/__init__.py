"""Portable state plus local backup and recovery services."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from nova_core.config import AppSettings
from nova_core.state.backup import BackupManager
from nova_core.state.integrity import StateIntegrityChecker
from nova_core.state.models import RuntimeStateSnapshot
from nova_core.state.recovery import RecoveryManager
from nova_core.state.service import StateService
from nova_core.state.store import StateStore


STATE_CATEGORIES = ("config", "memory", "audit", "vector_store", "workspace", "plugins", "backups", "state")


@dataclass(frozen=True)
class PortableState:
    nova_home: Path
    categories: dict[str, Path]
    enabled: bool = True

    def ensure(self) -> "PortableState":
        self.nova_home.mkdir(parents=True, exist_ok=True)
        for path in self.categories.values():
            path.mkdir(parents=True, exist_ok=True)
        return self

    def status(self) -> dict:
        return {
            "nova_home": str(self.nova_home),
            "portable_state_enabled": self.enabled,
            "state_categories": list(self.categories),
        }


def resolve_nova_home(settings: AppSettings) -> Path:
    return Path(settings.nova_home).expanduser().resolve()


def build_portable_state(settings: AppSettings, *, ensure: bool = True) -> PortableState:
    home = resolve_nova_home(settings)
    state = PortableState(
        nova_home=home,
        enabled=settings.portable_state_enabled,
        categories={category: home / category for category in STATE_CATEGORIES},
    )
    if ensure and settings.portable_state_enabled:
        state.ensure()
    return state


def apply_portable_state_defaults(settings: AppSettings, state: PortableState) -> AppSettings:
    return settings.model_copy(
        update={
            "data_dir": state.nova_home,
            "identity": settings.identity.model_copy(
                update={"device_id_path": state.nova_home / "config" / "device_identity.json"}
            ),
            "audit": settings.audit.model_copy(update={"log_path": state.nova_home / "audit" / "audit.jsonl"}),
            "memory": settings.memory.model_copy(update={"storage_path": state.nova_home / "memory" / "memory.json"}),
            "plugins": settings.plugins.model_copy(update={"plugins_path": state.nova_home / "plugins"}),
            "voice": settings.voice.model_copy(update={"recording_dir": state.nova_home / "workspace" / "voice_recordings"}),
            "tools": settings.tools.model_copy(update={"allowed_directories": [state.nova_home / "workspace"]}),
        }
    )


__all__ = [
    "BackupManager",
    "PortableState",
    "RecoveryManager",
    "RuntimeStateSnapshot",
    "STATE_CATEGORIES",
    "StateIntegrityChecker",
    "StateService",
    "StateStore",
    "apply_portable_state_defaults",
    "build_portable_state",
    "resolve_nova_home",
]
