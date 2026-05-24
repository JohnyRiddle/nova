"""Chat history errors."""


class ChatHistoryError(Exception):
    """Base chat history error."""


class ChatSessionNotFoundError(ChatHistoryError):
    """Raised when a chat session does not exist."""


class ChatSessionValidationError(ChatHistoryError):
    """Raised when chat session input is invalid."""


class ChatSessionStorageError(ChatHistoryError):
    """Raised when chat session storage cannot be read safely."""
