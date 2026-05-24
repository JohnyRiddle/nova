"""Manual microphone recording providers."""

from __future__ import annotations

import asyncio
import wave
from pathlib import Path
from typing import Protocol

from nova_core.voice.errors import VoiceProviderError


class MicrophoneRecorder(Protocol):
    provider_name: str

    async def record_to_file(
        self,
        duration_seconds: int,
        output_path: Path,
        sample_rate: int,
        channels: int,
    ) -> Path:
        ...


class DummyMicrophoneRecorder:
    provider_name = "dummy"

    async def record_to_file(
        self,
        duration_seconds: int,
        output_path: Path,
        sample_rate: int,
        channels: int,
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(output_path), "wb") as wav:
            wav.setnchannels(channels)
            wav.setsampwidth(2)
            wav.setframerate(sample_rate)
            wav.writeframes(b"\x00\x00" * max(1, sample_rate // 20) * channels)
        return output_path


class SoundDeviceMicrophoneRecorder:
    provider_name = "sounddevice"

    async def record_to_file(
        self,
        duration_seconds: int,
        output_path: Path,
        sample_rate: int,
        channels: int,
    ) -> Path:
        return await asyncio.to_thread(
            self._record_sync,
            duration_seconds,
            output_path,
            sample_rate,
            channels,
        )

    def _record_sync(
        self,
        duration_seconds: int,
        output_path: Path,
        sample_rate: int,
        channels: int,
    ) -> Path:
        try:
            import sounddevice as sd
            import soundfile as sf
        except ImportError as exc:
            raise VoiceProviderError("sounddevice/soundfile are not installed. Install nova-ai[voice].") from exc

        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            frames = int(duration_seconds * sample_rate)
            audio = sd.rec(frames, samplerate=sample_rate, channels=channels, dtype="float32")
            sd.wait()
            sf.write(str(output_path), audio, sample_rate)
        except Exception as exc:
            raise VoiceProviderError("Microphone recording failed safely.") from exc
        return output_path
