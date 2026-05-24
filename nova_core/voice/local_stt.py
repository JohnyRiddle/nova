"""Optional local STT providers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from nova_core.voice.errors import VoiceProviderError


class FasterWhisperSTTProvider:
    provider_name = "faster_whisper"
    allowed_extensions = {".wav", ".mp3", ".m4a", ".flac"}

    def __init__(
        self,
        *,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        language: str = "ru",
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.language = language
        self._model: Any | None = None

    async def transcribe(
        self,
        audio_input: bytes | str | None,
        context: dict | None = None,
    ) -> str:
        if isinstance(audio_input, bytes):
            raise VoiceProviderError("FasterWhisper STT does not support raw bytes in Phase 11.")
        if audio_input is None or not str(audio_input).strip():
            raise VoiceProviderError("FasterWhisper STT requires an audio file path.")

        path = Path(str(audio_input))
        self.validate_audio_path(path)
        model = self._load_model()
        try:
            segments, _info = model.transcribe(str(path), language=self.language)
            text = " ".join(segment.text.strip() for segment in segments if segment.text.strip())
        except Exception as exc:
            raise VoiceProviderError("FasterWhisper STT failed safely.") from exc

        if not text.strip():
            raise VoiceProviderError("FasterWhisper STT returned empty transcript.")
        return text

    def validate_audio_path(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            raise VoiceProviderError("Audio file was not found.")
        if path.suffix.lower() not in self.allowed_extensions:
            raise VoiceProviderError("Audio file extension is not supported.")

    def _load_model(self) -> Any:
        if self._model is not None:
            return self._model
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise VoiceProviderError("faster-whisper is not installed. Install nova-ai[voice].") from exc

        try:
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
        except Exception as exc:
            raise VoiceProviderError("FasterWhisper model could not be loaded.") from exc
        return self._model
