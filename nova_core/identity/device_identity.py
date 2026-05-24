"""Persistent local device identity."""

from __future__ import annotations

import json
import platform
from pathlib import Path

from nova_core.identity.models import DeviceIdentity


class DeviceIdentityStore:
    """Load or create a stable identity for the current device."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load_or_create(self) -> DeviceIdentity:
        if self.path.exists():
            return self.load()

        identity = DeviceIdentity(device_name=platform.node() or "windows-device")
        self.save(identity)
        return identity

    def load(self) -> DeviceIdentity:
        with self.path.open("r", encoding="utf-8") as stream:
            data = json.load(stream)
        return DeviceIdentity.model_validate(data)

    def save(self, identity: DeviceIdentity) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as stream:
            json.dump(identity.model_dump(mode="json"), stream, indent=2)
