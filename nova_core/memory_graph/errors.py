"""Memory graph errors."""


class MemoryGraphError(Exception):
    """Base memory graph error."""


class MemoryGraphDisabledError(MemoryGraphError):
    """Raised when memory graph is disabled."""


class MemoryGraphValidationError(MemoryGraphError):
    """Raised when memory graph input is invalid."""


class MemoryGraphNotFoundError(MemoryGraphError):
    """Raised when a memory graph item is missing."""


class MemoryGraphStorageError(MemoryGraphError):
    """Raised when graph storage cannot be read safely."""
