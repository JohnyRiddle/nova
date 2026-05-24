"""Tool system errors."""


class ToolError(Exception):
    """Base tool error."""


class ToolPermissionError(ToolError):
    """Raised when a tool call is not permitted."""


class ToolValidationError(ToolError):
    """Raised when a tool payload is invalid."""
