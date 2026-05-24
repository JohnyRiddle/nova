"""Text-to-speech provider interfaces and dummy implementation."""

from __future__ import annotations

from typing import Protocol

from nova_core.voice.errors import VoiceProviderError


class TTSProvider(Protocol):
    provider_name: str

    async def speak(
        self,
        text: str,
        context: dict | None = None,
    ) -> None:
        ...


class DummyTTSProvider:
    provider_name = "dummy"

    def __init__(self) -> None:
        self.last_spoken_text: str | None = None

    async def speak(
        self,
        text: str,
        context: dict | None = None,
    ) -> None:
        if not text.strip():
            raise VoiceProviderError("Dummy TTS received empty text.")
        self.last_spoken_text = text


class LocalTTSProvider:
    provider_name = "local"

    async def speak(
        self,
        text: str,
        context: dict | None = None,
    ) -> None:
        raise VoiceProviderError("Local TTS playback is not implemented in Phase 4.")
