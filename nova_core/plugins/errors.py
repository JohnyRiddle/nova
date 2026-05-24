"""Plugin system errors."""

from __future__ import annotations


class PluginError(Exception):
    """Base plugin error."""


class PluginManifestError(PluginError):
    """Raised when a plugin manifest is invalid."""


class PluginRegistryError(PluginError):
    """Raised when plugin registration fails."""


class PluginLoadError(PluginError):
    """Raised when a local plugin cannot be loaded."""


class PluginSecurityError(PluginError):
    """Raised when a plugin load request violates local safety rules."""


class PluginPermissionError(PluginError):
    """Raised when a plugin action is denied."""
