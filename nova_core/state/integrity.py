"""Integrity checks for local state snapshots."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from nova_core.state.models import RuntimeStateSnapshot


REQUIRED_SNAPSHOT_FIELDS = {
    "id",
    "created_at",
    "runtime_version",
    "memory_summary",
    "active_tasks",
    "config_summary",
    "metadata",
    "integrity_hash",
    "snapshot_type",
}


class StateIntegrityChecker:
    def __init__(self, state_dir: str | Path | None = None) -> None:
        self.state_dir = Path(state_dir).expanduser() if state_dir is not None else None

    def compute_hash(self, data: dict | RuntimeStateSnapshot) -> str:
        payload = data.to_dict(include_integrity_hash=False) if isinstance(data, RuntimeStateSnapshot) else dict(data)
        payload.pop("integrity_hash", None)
        serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def validate_snapshot(self, snapshot: RuntimeStateSnapshot | dict) -> dict:
        errors: list[str] = []
        warnings: list[str] = []
        data = snapshot.to_dict() if isinstance(snapshot, RuntimeStateSnapshot) else dict(snapshot)
        missing = sorted(REQUIRED_SNAPSHOT_FIELDS - set(data))
        if missing:
            errors.append(f"Missing required fields: {', '.join(missing)}")
        if data.get("snapshot_type") not in {"manual", "automatic", "pre_recovery", "shutdown", "startup"}:
            errors.append("Invalid snapshot_type.")
        expected_hash = data.get("integrity_hash")
        if expected_hash:
            actual_hash = self.compute_hash(data)
            if actual_hash != expected_hash:
                errors.append("Snapshot integrity hash mismatch.")
        else:
            warnings.append("Snapshot has no integrity hash.")
        return {"valid": not errors, "errors": errors, "warnings": warnings, "checked_files": 0}

    def validate_json_file(self, path: str | Path) -> dict:
        file_path = Path(path)
        errors: list[str] = []
        warnings: list[str] = []
        try:
            raw = json.loads(file_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"valid": False, "errors": [f"File not found: {file_path}"], "warnings": [], "checked_files": 1}
        except Exception as exc:
            return {"valid": False, "errors": [f"Invalid JSON: {exc}"], "warnings": [], "checked_files": 1}
        if isinstance(raw, dict) and REQUIRED_SNAPSHOT_FIELDS.issubset(raw):
            report = self.validate_snapshot(raw)
            report["checked_files"] = 1
            return report
        if not isinstance(raw, (dict, list)):
            errors.append("JSON root must be an object or list.")
        return {"valid": not errors, "errors": errors, "warnings": warnings, "checked_files": 1}

    def check_runtime_state(self) -> dict:
        return self.generate_integrity_report()

    def generate_integrity_report(self) -> dict:
        if self.state_dir is None or not self.state_dir.exists():
            return {"valid": True, "errors": [], "warnings": ["State directory is missing."], "checked_files": 0}
        errors: list[str] = []
        warnings: list[str] = []
        checked = 0
        for path in sorted(self.state_dir.glob("*.json")):
            report = self.validate_json_file(path)
            checked += report.get("checked_files", 0)
            errors.extend(f"{path.name}: {error}" for error in report.get("errors", []))
            warnings.extend(f"{path.name}: {warning}" for warning in report.get("warnings", []))
        return {"valid": not errors, "errors": errors, "warnings": warnings, "checked_files": checked}
