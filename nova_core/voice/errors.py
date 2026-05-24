"""Voice provider and pipeline errors."""


class VoiceProviderError(Exception):
    """Raised when an STT or TTS provider fails safely."""


class VoicePipelineError(Exception):
    """Raised when the voice pipeline cannot process input safely."""


class VoiceRuntimeError(Exception):
    """Raised when the voice runtime loop fails safely."""


class VoiceRuntimeDisabledError(VoiceRuntimeError):
    """Raised when voice runtime endpoints are disabled by configuration."""
