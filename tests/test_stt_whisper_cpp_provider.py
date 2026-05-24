import subprocess

import pytest

from nova_core.voice.errors import VoiceProviderError
from nova_core.voice.providers import WhisperCppSTTProvider


def make_provider(tmp_path, **overrides):
    binary = tmp_path / "whisper-main.exe"
    model = tmp_path / "ggml-small.bin"
    binary.write_text("binary", encoding="utf-8")
    model.write_text("model", encoding="utf-8")
    return WhisperCppSTTProvider(binary_path=binary, model_path=model, **overrides)


def test_whisper_cpp_success_uses_subprocess_shell_false(tmp_path, monkeypatch) -> None:
    audio = tmp_path / "speech.wav"
    audio.write_bytes(b"fake")
    provider = make_provider(tmp_path, threads=4, language="ru")
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0, stdout="[00:00:00.000 --> 00:00:01.000] привет nova\n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    transcript = provider.transcribe(audio_path=audio)

    command, kwargs = calls[0]
    assert transcript == "привет nova"
    assert kwargs["shell"] is False
    assert "-m" in command
    assert "-f" in command
    assert "-t" in command
    assert "4" in command
    assert "-l" in command
    assert "ru" in command


def test_whisper_cpp_missing_binary_safe_error(tmp_path) -> None:
    model = tmp_path / "ggml.bin"
    model.write_text("model", encoding="utf-8")
    audio = tmp_path / "speech.wav"
    audio.write_bytes(b"fake")
    provider = WhisperCppSTTProvider(binary_path=tmp_path / "missing.exe", model_path=model)

    with pytest.raises(VoiceProviderError, match="binary path"):
        provider.transcribe(audio_path=audio)


def test_whisper_cpp_missing_model_safe_error(tmp_path) -> None:
    binary = tmp_path / "main.exe"
    binary.write_text("binary", encoding="utf-8")
    audio = tmp_path / "speech.wav"
    audio.write_bytes(b"fake")
    provider = WhisperCppSTTProvider(binary_path=binary, model_path=tmp_path / "missing.bin")

    with pytest.raises(VoiceProviderError, match="model path"):
        provider.transcribe(audio_path=audio)


def test_whisper_cpp_missing_audio_safe_error(tmp_path) -> None:
    provider = make_provider(tmp_path)

    with pytest.raises(VoiceProviderError, match="Audio file"):
        provider.transcribe(audio_path=tmp_path / "missing.wav")


def test_whisper_cpp_unsupported_extension(tmp_path) -> None:
    audio = tmp_path / "speech.txt"
    audio.write_text("not audio", encoding="utf-8")
    provider = make_provider(tmp_path)

    with pytest.raises(VoiceProviderError, match="Unsupported audio extension"):
        provider.transcribe(audio_path=audio)


def test_whisper_cpp_nonzero_exit_safe_error(tmp_path, monkeypatch) -> None:
    audio = tmp_path / "speech.wav"
    audio.write_bytes(b"fake")
    provider = make_provider(tmp_path)

    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(command, 1, stdout="", stderr="failed")

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(VoiceProviderError, match="non-zero"):
        provider.transcribe(audio_path=audio)


def test_whisper_cpp_bytes_are_written_to_temp_file(tmp_path, monkeypatch) -> None:
    provider = make_provider(tmp_path)

    def fake_run(command, **kwargs):
        audio_index = command.index("-f") + 1
        assert command[audio_index].endswith(".wav")
        return subprocess.CompletedProcess(command, 0, stdout="hello from bytes\n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    assert provider.transcribe(audio=b"fake wav") == "hello from bytes"
