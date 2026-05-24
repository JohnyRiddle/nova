"""Safe system command errors."""


class SystemCommandError(Exception):
    """Base system command error."""


class SystemCommandDenied(SystemCommandError):
    """Raised when a command is denied by allowlist or policy."""


class SystemCommandExecutionError(SystemCommandError):
    """Raised when an allowlisted command fails to start."""
