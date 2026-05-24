"""Desktop runtime client errors."""


class RuntimeClientError(Exception):
    """Base runtime client error."""


class RuntimeServerUnavailableError(RuntimeClientError):
    """Raised when Runtime API is unavailable."""


class RuntimeClientTimeoutError(RuntimeClientError):
    """Raised when Runtime API times out."""


class RuntimeClientInvalidResponseError(RuntimeClientError):
    """Raised when Runtime API returns invalid data."""
