"""Speech-to-text provider interfaces and dummy implementation."""

from __future__ import annotations

from typing import Protocol

from nova_core.voice.errors import VoiceProviderError


class STTProvider(Protocol):
    provider_name: str

    async def transcribe(
        self,
        audio_input: bytes | str | None,
        context: dict | None = None,
    ) -> str:
        ...


class DummySTTProvider:
    provider_name = "dummy"

    async def transcribe(
        self,
        audio_input: bytes | str | None,
        context: dict | None = None,
    ) -> str:
        if audio_input is None:
            raise VoiceProviderError("Dummy STT received empty input.")
        if isinstance(audio_input, bytes):
            if not audio_input:
                raise VoiceProviderError("Dummy STT received empty input.")
            try:
                text = audio_input.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise VoiceProviderError("Dummy STT can only decode UTF-8 bytes.") from exc
        else:
            text = audio_input

        if not text.strip():
            raise VoiceProviderError("Dummy STT received empty input.")
        return text
