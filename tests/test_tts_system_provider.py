import builtins

import pytest

from nova_core.voice.errors import VoiceProviderError
from nova_core.voice.providers import SystemTTSProvider


class FakePyttsx3:
    def __init__(self, engine):
        self.engine = engine

    def init(self):
        return self.engine


class FakeEngine:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.properties = {}
        self.said = []
        self.ran = False

    def setProperty(self, name, value):
        self.properties[name] = value

    def say(self, text):
        if self.fail:
            raise RuntimeError("audio unavailable")
        self.said.append(text)

    def runAndWait(self):
        self.ran = True


def patch_import(monkeypatch, fake_module):
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "pyttsx3":
            return fake_module
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)


def test_system_tts_lazy_import_success(monkeypatch) -> None:
    engine = FakeEngine()
    patch_import(monkeypatch, FakePyttsx3(engine))
    provider = SystemTTSProvider(rate=150, volume=0.8, voice="test-voice")

    result = provider.synthesize("hello")

    assert result.metadata["provider"] == "system"
    assert result.metadata["engine"] == "pyttsx3"
    assert result.metadata["spoken"] is True
    assert result.metadata["fallback_used"] is False
    assert engine.properties["rate"] == 150
    assert engine.properties["volume"] == 0.8
    assert engine.properties["voice"] == "test-voice"
    assert engine.said == ["hello"]
    assert engine.ran is True


def test_system_tts_missing_dependency(monkeypatch) -> None:
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "pyttsx3":
            raise ImportError("missing")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    provider = SystemTTSProvider()

    with pytest.raises(VoiceProviderError, match="pyttsx3 is not installed"):
        provider.synthesize("hello")


def test_system_tts_engine_failure(monkeypatch) -> None:
    patch_import(monkeypatch, FakePyttsx3(FakeEngine(fail=True)))
    provider = SystemTTSProvider()

    with pytest.raises(VoiceProviderError, match="synthesis failed"):
        provider.synthesize("hello")


def test_system_tts_disabled() -> None:
    provider = SystemTTSProvider(enabled=False)

    with pytest.raises(VoiceProviderError, match="disabled"):
        provider.synthesize("hello")
