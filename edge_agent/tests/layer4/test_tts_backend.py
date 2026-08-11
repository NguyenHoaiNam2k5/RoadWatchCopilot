"""Tests for fake and Piper offline TTS adapters."""

import asyncio
import wave
from pathlib import Path

import pytest

from edge_agent.src.layer4.tts_backend import (
    FakeTTSBackend,
    PiperTTSBackend,
    TTSInvalidOutputError,
    TTSSynthesisError,
    TTSUnavailableError,
    validate_wav,
)


def _write_test_wav(path: Path) -> None:
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16_000)
        wav_file.writeframes(bytes(320))


def test_fake_tts_receives_text_and_creates_valid_wav(tmp_path: Path) -> None:
    backend = FakeTTSBackend()
    output_path = tmp_path / "warning.wav"

    result = asyncio.run(
        backend.synthesize("Chú ý nguy cơ va chạm phía trước.", output_path)
    )

    assert result == output_path
    assert backend.texts == ["Chú ý nguy cơ va chạm phía trước."]
    assert validate_wav(output_path) == output_path


@pytest.mark.parametrize("text", ["", "   "])
def test_fake_tts_rejects_empty_text(tmp_path: Path, text: str) -> None:
    with pytest.raises(TTSSynthesisError, match="non-empty"):
        asyncio.run(FakeTTSBackend().synthesize(text, tmp_path / "empty.wav"))


def test_fake_tts_supports_forced_typed_failure(tmp_path: Path) -> None:
    backend = FakeTTSBackend(forced_error=TTSSynthesisError("forced"))

    with pytest.raises(TTSSynthesisError, match="forced"):
        asyncio.run(backend.synthesize("Cảnh báo.", tmp_path / "forced.wav"))


def test_validate_wav_rejects_invalid_or_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "invalid.wav"
    path.write_bytes(b"not a wav")

    with pytest.raises(TTSInvalidOutputError):
        validate_wav(path)


def test_piper_reports_missing_artifacts_clearly(tmp_path: Path) -> None:
    backend = PiperTTSBackend(
        tmp_path / "missing-piper",
        tmp_path / "missing-model.onnx",
        model_config_path=tmp_path / "missing-model.onnx.json",
    )

    with pytest.raises(TTSUnavailableError, match="Missing Piper artifact"):
        asyncio.run(backend.synthesize("Cảnh báo.", tmp_path / "output.wav"))


def test_piper_uses_modern_cli_arguments_and_validates_output(
    tmp_path: Path, monkeypatch
) -> None:
    binary = tmp_path / "piper"
    model = tmp_path / "voice.onnx"
    config = tmp_path / "voice.onnx.json"
    for path in (binary, model, config):
        path.write_bytes(b"fixture")
    output = tmp_path / "spoken.wav"
    captured_args: tuple[str, ...] | None = None

    class FakeProcess:
        returncode = 0

        async def communicate(self):
            _write_test_wav(output)
            return b"", b""

    async def fake_create_subprocess_exec(*args, **_kwargs):
        nonlocal captured_args
        captured_args = args
        return FakeProcess()

    monkeypatch.setattr(
        "edge_agent.src.layer4.tts_backend.asyncio.create_subprocess_exec",
        fake_create_subprocess_exec,
    )
    backend = PiperTTSBackend(binary, model, model_config_path=config)

    result = asyncio.run(backend.synthesize("Chú ý lệch làn.", output))

    assert result == output
    assert captured_args == (
        str(binary),
        "-m",
        str(model),
        "-f",
        str(output),
        "-c",
        str(config),
        "--",
        "Chú ý lệch làn.",
    )
