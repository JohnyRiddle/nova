"""Voice runtime dataclass schemas shared by API and tests."""

from nova_core.voice.runtime import VoiceRuntimeStatus, VoiceTurnResult
from nova_core.voice.providers import VoiceSynthesisResult

__all__ = ["VoiceRuntimeStatus", "VoiceSynthesisResult", "VoiceTurnResult"]
