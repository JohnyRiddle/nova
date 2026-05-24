"""Voice provider factories and runtime loop provider interfaces."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Any, Protocol

from nova_core.config import AppSettings
from nova_core.voice.errors import VoiceProviderError
from nova_core.voice.local_stt import FasterWhisperSTTProvider
from nova_core.voice.local_tts import SileroTTSProvider
from nova_core.voice.microphone import DummyMicrophoneRecorder, MicrophoneRecorder, SoundDeviceMicrophoneRecorder
from nova_core.voice.stt import DummySTTProvider as PipelineDummySTTProvider
from nova_core.voice.stt import STTProvider
from nova_core.voice.tts import DummyTTSProvider as PipelineDummyTTSProvider
from nova_core.voice.tts import TTSProvider


class SpeechToTextProvider(Protocol):
    name: str

    def transcribe(
        self,
        audio: bytes | None = None,
        *,
        text_hint: str | None = None,
        audio_path: str | Path | None = None,
    ) -> str:
        ...


@dataclass
class VoiceSynthesisResult:
    text: str
    audio_path: str | None = None
    audio_bytes: bytes | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class TextToSpeechProvider(Protocol):
    name: str

    def synthesize(self, text: str) -> VoiceSynthesisResult:
        ...


class DummySTTProvider:
    name = "dummy"

    def transcribe(
        self,
        audio: bytes | None = None,
        *,
        text_hint: str | None = None,
        audio_path: str | Path | None = None,
    ) -> str:
        if text_hint is not None:
            return text_hint
        if audio_path is not None:
            return Path(audio_path).stem
        if audio:
            try:
                return audio.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise VoiceProviderError("Dummy runtime STT only accepts UTF-8 bytes.") from exc
        return ""


class WhisperCppSTTProvider:
    name = "whisper_cpp"
    allowed_extensions = {".wav", ".webm", ".mp3", ".m4a", ".flac", ".ogg"}

    def __init__(
        self,
        *,
        enabled: bool = True,
        binary_path: str | Path | None = None,
        model_path: str | Path | None = None,
        threads: int = 8,
        language: str = "ru",
        translate: bool = False,
        timeout_seconds: float = 120.0,
    ) -> None:
        self.enabled = enabled
        self.binary_path = Path(binary_path).expanduser() if binary_path else None
        self.model_path = Path(model_path).expanduser() if model_path else None
        self.threads = threads
        self.language = language
        self.translate = translate
        self.timeout_seconds = timeout_seconds

    def transcribe(
        self,
        audio: bytes | None = None,
        *,
        text_hint: str | None = None,
        audio_path: str | Path | None = None,
    ) -> str:
        if text_hint is not None and not audio and audio_path is None:
            return text_hint
        if audio_path is None and audio is None:
            raise VoiceProviderError("Whisper.cpp STT requires an audio file path or audio bytes.")
        if audio_path is not None:
            return self._transcribe_file(Path(audio_path))
        suffix = ".wav"
        with tempfile.NamedTemporaryFile(prefix="nova_stt_", suffix=suffix, delete=False) as handle:
            handle.write(audio or b"")
            temp_path = Path(handle.name)
        try:
            return self._transcribe_file(temp_path)
        finally:
            temp_path.unlink(missing_ok=True)

    def _transcribe_file(self, audio_path: Path) -> str:
        if not self.enabled:
            raise VoiceProviderError("Whisper.cpp STT provider is disabled.")
        binary = self._required_existing_file(self.binary_path, "Whisper.cpp binary path is not configured.")
        model = self._required_existing_file(self.model_path, "Whisper.cpp model path is not configured.")
        resolved_audio = audio_path.expanduser().resolve()
        if not resolved_audio.exists() or not resolved_audio.is_file():
            raise VoiceProviderError("Audio file for STT does not exist.")
        if resolved_audio.suffix.lower() not in self.allowed_extensions:
            raise VoiceProviderError("Unsupported audio extension for STT.")
        command = [
            str(binary),
            "-m",
            str(model),
            "-f",
            str(resolved_audio),
            "-l",
            self.language,
            "-t",
            str(self.threads),
            "-nt",
        ]
        if self.translate:
            command.append("-tr")
        try:
            completed = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                shell=False,
            )
        except FileNotFoundError as exc:
            raise VoiceProviderError("Whisper.cpp binary was not found.") from exc
        except subprocess.TimeoutExpired as exc:
            raise VoiceProviderError("Whisper.cpp STT timed out safely.") from exc
        except OSError as exc:
            raise VoiceProviderError("Whisper.cpp STT failed to start safely.") from exc
        if completed.returncode != 0:
            raise VoiceProviderError("Whisper.cpp STT returned a non-zero exit code.")
        transcript = self._parse_transcript(completed.stdout)
        if not transcript:
            raise VoiceProviderError("Whisper.cpp STT returned an empty transcript.")
        return transcript

    def _required_existing_file(self, path: Path | None, message: str) -> Path:
        if path is None:
            raise VoiceProviderError(message)
        resolved = path.resolve()
        if not resolved.exists() or not resolved.is_file():
            raise VoiceProviderError(message)
        return resolved

    def _parse_transcript(self, output: str) -> str:
        lines = []
        timestamp_pattern = re.compile(r"^\s*\[[^\]]+\]\s*")
        for line in output.splitlines():
            cleaned = timestamp_pattern.sub("", line).strip()
            if cleaned:
                lines.append(cleaned)
        return " ".join(lines).strip()


class DummyTTSProvider:
    name = "dummy"

    def synthesize(self, text: str) -> VoiceSynthesisResult:
        return VoiceSynthesisResult(
            text=text,
            audio_path=None,
            audio_bytes=None,
            metadata={"provider": self.name, "spoken": False, "fallback_used": False},
        )


class SystemTTSProvider:
    name = "system"

    def __init__(
        self,
        *,
        enabled: bool = True,
        engine: str = "pyttsx3",
        voice: str | None = None,
        rate: int = 180,
        volume: float = 1.0,
        save_audio: bool = False,
        audio_dir: str | None = None,
    ) -> None:
        self.enabled = enabled
        self.engine_name = engine
        self.voice = voice
        self.rate = rate
        self.volume = volume
        self.save_audio = save_audio
        self.audio_dir = audio_dir
        self._engine: Any | None = None

    def synthesize(self, text: str) -> VoiceSynthesisResult:
        if not self.enabled:
            raise VoiceProviderError("System TTS provider is disabled.")
        if not text.strip():
            raise VoiceProviderError("System TTS received empty text.")
        if self.engine_name != "pyttsx3":
            raise VoiceProviderError(f"Unsupported system TTS engine: {self.engine_name}")
        engine = self._get_engine()
        try:
            engine.setProperty("rate", self.rate)
            engine.setProperty("volume", self.volume)
            if self.voice:
                engine.setProperty("voice", self.voice)
            engine.say(text)
            engine.runAndWait()
        except Exception as exc:
            raise VoiceProviderError("System TTS synthesis failed safely.") from exc
        return VoiceSynthesisResult(
            text=text,
            audio_path=None,
            audio_bytes=None,
            metadata={
                "provider": self.name,
                "engine": self.engine_name,
                "spoken": True,
                "fallback_used": False,
                "voice": self.voice,
                "rate": self.rate,
                "volume": self.volume,
            },
        )

    def _get_engine(self) -> Any:
        if self._engine is not None:
            return self._engine
        try:
            import pyttsx3  # type: ignore[import-not-found]
        except ImportError as exc:
            raise VoiceProviderError("pyttsx3 is not installed.") from exc
        try:
            self._engine = pyttsx3.init()
        except Exception as exc:
            raise VoiceProviderError("pyttsx3 engine initialization failed safely.") from exc
        return self._engine


def create_stt_provider(settings: AppSettings) -> STTProvider:
    provider_name = settings.voice.stt_provider.strip().lower()
    if provider_name == "dummy":
        return PipelineDummySTTProvider()
    if provider_name in {"faster_whisper", "faster-whisper"}:
        config = settings.voice.faster_whisper
        return FasterWhisperSTTProvider(
            model_size=str(config.get("model_size", "small")),
            device=str(config.get("device", "cpu")),
            compute_type=str(config.get("compute_type", "int8")),
            language=str(config.get("language", "ru")),
        )
    raise VoiceProviderError(f"Unknown STT provider: {settings.voice.stt_provider}")


def create_tts_provider(settings: AppSettings) -> TTSProvider:
    provider_name = settings.voice.tts_provider.strip().lower()
    if provider_name == "dummy":
        return PipelineDummyTTSProvider()
    if provider_name == "silero":
        config = settings.voice.silero
        return SileroTTSProvider(
            language=str(config.get("language", "ru")),
            speaker=str(config.get("speaker", "aidar")),
            sample_rate=int(config.get("sample_rate", 48000)),
            device=str(config.get("device", "cpu")),
        )
    raise VoiceProviderError(f"Unknown TTS provider: {settings.voice.tts_provider}")


def create_microphone_recorder(settings: AppSettings) -> MicrophoneRecorder:
    provider_name = settings.voice.microphone_provider.strip().lower()
    if provider_name == "dummy":
        return DummyMicrophoneRecorder()
    if provider_name == "sounddevice":
        return SoundDeviceMicrophoneRecorder()
    raise VoiceProviderError(f"Unknown microphone provider: {settings.voice.microphone_provider}")


def create_runtime_stt_provider(settings: AppSettings) -> SpeechToTextProvider:
    provider_name = settings.voice_runtime.stt_provider.strip().lower()
    if provider_name == "dummy":
        return DummySTTProvider()
    if provider_name in {"whisper_cpp", "whisper-cpp"}:
        config = settings.stt.whisper_cpp
        return WhisperCppSTTProvider(
            enabled=config.enabled,
            binary_path=config.binary_path,
            model_path=config.model_path,
            threads=config.threads,
            language=config.language,
            translate=config.translate,
            timeout_seconds=max(30.0, float(settings.voice_runtime.max_audio_seconds) * 4),
        )
    raise VoiceProviderError(f"Unknown voice runtime STT provider: {settings.voice_runtime.stt_provider}")


def create_runtime_tts_provider(settings: AppSettings) -> TextToSpeechProvider:
    provider_name = settings.voice_runtime.tts_provider.strip().lower()
    if provider_name == "dummy":
        return DummyTTSProvider()
    if provider_name == "system":
        config = settings.tts.system
        return SystemTTSProvider(
            enabled=config.enabled,
            engine=config.engine,
            voice=config.voice,
            rate=config.rate,
            volume=config.volume,
            save_audio=config.save_audio,
            audio_dir=str(config.audio_dir),
        )
    raise VoiceProviderError(f"Unknown voice runtime TTS provider: {settings.voice_runtime.tts_provider}")


def create_runtime_fallback_tts_provider(settings: AppSettings) -> TextToSpeechProvider:
    provider_name = settings.voice_runtime.tts_fallback_provider.strip().lower()
    if provider_name == "dummy":
        return DummyTTSProvider()
    if provider_name == "system":
        config = settings.tts.system
        return SystemTTSProvider(
            enabled=config.enabled,
            engine=config.engine,
            voice=config.voice,
            rate=config.rate,
            volume=config.volume,
            save_audio=config.save_audio,
            audio_dir=str(config.audio_dir),
        )
    raise VoiceProviderError(f"Unknown voice runtime fallback TTS provider: {settings.voice_runtime.tts_fallback_provider}")
