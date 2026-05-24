"""Trust levels used to gate future capabilities."""

from enum import IntEnum


class TrustLevel(IntEnum):
    """Ordered trust levels from least to most privileged."""

    BLOCKED = -1
    UNKNOWN = 0
    EXTERNAL = 10
    LIMITED = 20
    TRUSTED = 30
    ROOT = 40

    def allows(self, required: "TrustLevel") -> bool:
        if self is TrustLevel.BLOCKED:
            return False
        return self >= required
