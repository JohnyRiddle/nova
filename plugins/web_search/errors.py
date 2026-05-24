"""Safe web plugin errors."""

from __future__ import annotations


class WebSearchError(Exception):
    """Base web search error."""


class WebSearchProviderError(WebSearchError):
    """Raised when the provider cannot return safe results."""


class WebSearchValidationError(WebSearchError):
    """Raised when a web command input is invalid."""
