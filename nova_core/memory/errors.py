"""Memory errors."""


class MemoryError(Exception):
    """Base memory error."""


class MemoryStoreError(MemoryError):
    """Raised when memory storage cannot be read or written safely."""


class MemoryGovernanceError(MemoryError):
    """Raised when memory governance rejects an item."""


class MemoryPermissionError(MemoryError):
    """Raised when permission or confirmation denies a memory action."""
