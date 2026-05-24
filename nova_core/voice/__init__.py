"""Voice pipeline contracts and dummy providers."""

from nova_core.voice.errors import VoicePipelineError, VoiceProviderError
from nova_core.voice.microphone import DummyMicrophoneRecorder, MicrophoneRecorder, SoundDeviceMicrophoneRecorder
from nova_core.voice.pipeline import SAFE_VOICE_ERROR_MESSAGE, VoicePipeline
from nova_core.voice.providers import (
    SpeechToTextProvider,
    SystemTTSProvider,
    TextToSpeechProvider,
    VoiceSynthesisResult,
    create_microphone_recorder,
    create_runtime_fallback_tts_provider,
    create_runtime_stt_provider,
    create_runtime_tts_provider,
    create_stt_provider,
    create_tts_provider,
)
from nova_core.voice.runtime import VoiceRuntime, VoiceRuntimeStatus, VoiceTurnResult
from nova_core.voice.state import VoiceState
from nova_core.voice.stt import DummySTTProvider, STTProvider
from nova_core.voice.tts import DummyTTSProvider, LocalTTSProvider, TTSProvider

__all__ = [
    "DummySTTProvider",
    "DummyTTSProvider",
    "DummyMicrophoneRecorder",
    "LocalTTSProvider",
    "MicrophoneRecorder",
    "SAFE_VOICE_ERROR_MESSAGE",
    "STTProvider",
    "SoundDeviceMicrophoneRecorder",
    "SpeechToTextProvider",
    "SystemTTSProvider",
    "TTSProvider",
    "TextToSpeechProvider",
    "VoicePipeline",
    "VoicePipelineError",
    "VoiceProviderError",
    "VoiceRuntime",
    "VoiceRuntimeStatus",
    "VoiceState",
    "VoiceSynthesisResult",
    "VoiceTurnResult",
    "create_microphone_recorder",
    "create_runtime_fallback_tts_provider",
    "create_runtime_stt_provider",
    "create_runtime_tts_provider",
    "create_stt_provider",
    "create_tts_provider",
]
