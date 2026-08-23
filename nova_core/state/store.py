"""Atomic local state snapshot store."""

from __future__ import annotations

import json
import os
from pathlib import Path

from nova_core.state.integrity import StateIntegrityChecker
from nova_core.state.models import RuntimeStateSnapshot


class StateStore:
    def __init__(
        self,
        state_dir: str | Path,
        *,
        integrity_checker: StateIntegrityChecker | None = None,
        atomic_writes: bool = True,
    ) -> None:
        self.state_dir = Path(state_dir).expanduser()
        self.snapshots_dir = self.state_dir / "snapshots"
        self.latest_path = self.state_dir / "latest_snapshot"
        self.integrity_checker = integrity_checker or StateIntegrityChecker(self.snapshots_dir)
        self.atomic_writes = atomic_writes
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)

    def save_snapshot(self, snapshot: RuntimeStateSnapshot) -> RuntimeStateSnapshot:
        if not snapshot.integrity_hash:
            snapshot.integrity_hash = self.integrity_checker.compute_hash(snapshot)
        path = self._snapshot_path(snapshot.id)
        if path.exists():
            raise FileExistsError(f"Snapshot already exists: {snapshot.id}")
        self._write_json(path, snapshot.to_dict())
        self._write_text(self.latest_path, snapshot.id)
        return snapshot

    def load_snapshot(self, snapshot_id: str) -> RuntimeStateSnapshot | None:
        path = self._snapshot_path(snapshot_id)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            report = self.integrity_checker.validate_snapshot(data)
            if not report["valid"]:
                return None
            return RuntimeStateSnapshot.from_dict(data)
        except Exception:
            return None

    def get_latest_snapshot(self) -> RuntimeStateSnapshot | None:
        try:
            latest_id = self.latest_path.read_text(encoding="utf-8").strip()
        except Exception:
            latest_id = ""
        if latest_id:
            latest = self.load_snapshot(latest_id)
            if latest is not None:
                return latest
        snapshots = self.list_snapshots()
        return snapshots[-1] if snapshots else None

    def list_snapshots(self) -> list[RuntimeStateSnapshot]:
        snapshots: list[RuntimeStateSnapshot] = []
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        for path in sorted(self.snapshots_dir.glob("*.json")):
            snapshot = self.load_snapshot(path.stem)
            if snapshot is not None:
                snapshots.append(snapshot)
        return sorted(snapshots, key=lambda snapshot: (snapshot.created_at, snapshot.id))

    def delete_snapshot(self, snapshot_id: str) -> bool:
        path = self._snapshot_path(snapshot_id)
        if not path.exists():
            return False
        try:
            path.unlink()
            if self.latest_path.exists() and self.latest_path.read_text(encoding="utf-8").strip() == snapshot_id:
                latest = self.get_latest_snapshot()
                self._write_text(self.latest_path, latest.id if latest else "")
            return True
        except Exception:
            return False

    def _snapshot_path(self, snapshot_id: str) -> Path:
        return self.snapshots_dir / f"{snapshot_id}.json"

    def _write_json(self, path: Path, data: dict) -> None:
        serialized = json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
        self._write_text(path, serialized)

    def _write_text(self, path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not self.atomic_writes:
            path.write_text(content, encoding="utf-8")
            return
        temp_path = path.with_name(f".{path.name}.tmp")
        with temp_path.open("w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass
        os.replace(temp_path, path)
