"""Optional local TTS providers."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from nova_core.voice.errors import VoiceProviderError


class SileroTTSProvider:
    provider_name = "silero"

    def __init__(
        self,
        *,
        language: str = "ru",
        speaker: str = "aidar",
        sample_rate: int = 48000,
        device: str = "cpu",
    ) -> None:
        self.language = language
        self.speaker = speaker
        self.sample_rate = sample_rate
        self.device = device
        self._model: Any | None = None
        self.last_output_path: Path | None = None

    async def speak(
        self,
        text: str,
        context: dict | None = None,
    ) -> None:
        self.synthesize_to_file(text)

    def synthesize_to_file(self, text: str) -> Path:
        if not text.strip():
            raise VoiceProviderError("Silero TTS received empty text.")
        model, torch = self._load_model()
        output_path = Path(tempfile.gettempdir()) / "nova_silero_tts.wav"
        try:
            model.save_wav(
                text=text,
                speaker=self.speaker,
                sample_rate=self.sample_rate,
                audio_path=str(output_path),
            )
        except Exception as exc:
            raise VoiceProviderError("Silero TTS synthesis failed safely.") from exc
        self.last_output_path = output_path
        return output_path

    def _load_model(self) -> tuple[Any, Any]:
        if self._model is not None:
            try:
                import torch
            except ImportError as exc:
                raise VoiceProviderError("torch is not installed. Install nova-ai[voice-tts].") from exc
            return self._model, torch

        try:
            import torch
        except ImportError as exc:
            raise VoiceProviderError("torch is not installed. Install nova-ai[voice-tts].") from exc

        try:
            model, _example_text = torch.hub.load(
                repo_or_dir="snakers4/silero-models",
                model="silero_tts",
                language=self.language,
                speaker=f"v3_{self.language}",
            )
            model.to(self.device)
        except Exception as exc:
            raise VoiceProviderError("Silero TTS model could not be loaded.") from exc
        self._model = model
        return model, torch
