"""LLM provider errors."""


class LLMProviderError(Exception):
    """Raised when an LLM provider cannot generate a response safely."""


class LLMConfigurationError(LLMProviderError):
    """Raised when provider configuration is missing or unsafe."""


class LLMTimeoutError(LLMProviderError):
    """Raised when local inference exceeds its timeout."""


class LLMModelNotFoundError(LLMProviderError):
    """Raised when the configured local model is not available."""


class LLMResponseError(LLMProviderError):
    """Raised when an LLM provider returns an invalid response."""
