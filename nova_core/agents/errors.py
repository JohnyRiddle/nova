"""Agent runtime errors."""


class AgentError(Exception):
    """Base agent error."""


class AgentNotFoundError(AgentError):
    """Raised when no enabled agent can handle a task."""


class AgentPermissionError(AgentError):
    """Raised when an agent task is denied by policy."""
