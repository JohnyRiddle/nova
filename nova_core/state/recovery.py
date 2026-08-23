"""Deterministic local recovery manager."""

from __future__ import annotations

import json
from pathlib import Path

from nova_core.state.models import RuntimeStateSnapshot
from nova_core.state.store import StateStore


class RecoveryManager:
    def __init__(self, store: StateStore, memory_path: str | Path | None = None) -> None:
        self.store = store
        self.memory_path = Path(memory_path).expanduser() if memory_path is not None else None
        self._last_report = {
            "recovered": False,
            "used_snapshot": None,
            "warnings": [],
            "repaired_files": [],
            "failed_files": [],
        }

    def recover_latest_valid_state(self) -> RuntimeStateSnapshot | None:
        warnings: list[str] = []
        for snapshot in reversed(self.store.list_snapshots()):
            report = self.store.integrity_checker.validate_snapshot(snapshot)
            if report["valid"]:
                self._last_report = {
                    "recovered": True,
                    "used_snapshot": snapshot.id,
                    "warnings": warnings,
                    "repaired_files": [],
                    "failed_files": [],
                }
                return snapshot
            warnings.extend(report["errors"])
        self._last_report = {
            "recovered": False,
            "used_snapshot": None,
            "warnings": warnings or ["No valid snapshots available."],
            "repaired_files": [],
            "failed_files": [],
        }
        return None

    def recover_snapshot(self, snapshot_id: str) -> RuntimeStateSnapshot | None:
        snapshot = self.store.load_snapshot(snapshot_id)
        self._last_report = {
            "recovered": snapshot is not None,
            "used_snapshot": snapshot.id if snapshot else None,
            "warnings": [] if snapshot else [f"Snapshot unavailable or invalid: {snapshot_id}"],
            "repaired_files": [],
            "failed_files": [] if snapshot else [snapshot_id],
        }
        return snapshot

    def attempt_memory_repair(self) -> dict:
        if self.memory_path is None:
            return {"repaired_files": [], "failed_files": [], "warnings": ["No memory path configured."]}
        try:
            raw = json.loads(self.memory_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return {"repaired_files": [], "failed_files": [], "warnings": []}
        except FileNotFoundError:
            self.memory_path.parent.mkdir(parents=True, exist_ok=True)
            self.memory_path.write_text("[]\n", encoding="utf-8")
            return {"repaired_files": [str(self.memory_path)], "failed_files": [], "warnings": ["Memory file was missing."]}
        except Exception:
            corrupt_path = self.memory_path.with_suffix(self.memory_path.suffix + ".corrupt")
            try:
                if self.memory_path.exists():
                    self.memory_path.replace(corrupt_path)
                self.memory_path.write_text("[]\n", encoding="utf-8")
                return {
                    "repaired_files": [str(self.memory_path)],
                    "failed_files": [],
                    "warnings": [f"Corrupt memory moved to {corrupt_path.name}."],
                }
            except Exception as exc:
                return {"repaired_files": [], "failed_files": [str(self.memory_path)], "warnings": [str(exc)]}
        return {"repaired_files": [], "failed_files": [str(self.memory_path)], "warnings": ["Memory JSON root was not a list."]}

    def generate_recovery_report(self) -> dict:
        return dict(self._last_report)
