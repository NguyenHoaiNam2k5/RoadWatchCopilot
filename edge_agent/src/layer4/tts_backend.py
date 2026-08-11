"""Offline, non-streaming text-to-speech backends for Layer 4."""

import asyncio
import wave
from pathlib import Path
from typing import Protocol

from .config import DEFAULT_CONFIG


class TTSError(RuntimeError):
    """Base class for typed TTS failures."""


class TTSUnavailableError(TTSError):
    """The configured offline TTS runtime or voice is unavailable."""


class TTSSynthesisError(TTSError):
    """The TTS process failed or exceeded its functional timeout."""


class TTSInvalidOutputError(TTSError):
    """The generated artifact is not a readable, non-empty WAV file."""


class TTSBackend(Protocol):
    """Backend contract consumed by Layer 4 orchestration."""

    async def synthesize(self, text: str, output_path: Path) -> Path:
        """Synthesize a complete WAV file without playing it."""


class FakeTTSBackend:
    """Deterministic backend that writes a short valid silent WAV fixture."""

    def __init__(
        self,
        *,
        sample_rate: int = 16_000,
        duration_seconds: float = 0.05,
        forced_error: Exception | None = None,
    ) -> None:
        if sample_rate <= 0 or duration_seconds <= 0:
            raise ValueError("sample_rate and duration_seconds must be positive")
        self.sample_rate = sample_rate
        self.duration_seconds = duration_seconds
        self.forced_error = forced_error
        self.texts: list[str] = []

    async def synthesize(self, text: str, output_path: Path) -> Path:
        _validate_text(text)
        self.texts.append(text)
        if self.forced_error is not None:
            raise self.forced_error

        output_path.parent.mkdir(parents=True, exist_ok=True)
        frame_count = max(1, round(self.sample_rate * self.duration_seconds))
        try:
            with wave.open(str(output_path), "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(self.sample_rate)
                wav_file.writeframes(bytes(frame_count * 2))
        except (OSError, wave.Error) as exc:
            raise TTSSynthesisError(f"Unable to write fake WAV: {exc}") from exc
        return validate_wav(output_path)


class PiperTTSBackend:
    """Subprocess adapter for a pre-installed, local Piper CLI and voice."""

    def __init__(
        self,
        binary_path: Path,
        model_path: Path,
        *,
        model_config_path: Path | None = None,
        timeout_seconds: float = DEFAULT_CONFIG.tts_timeout_seconds,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be greater than zero")
        self.binary_path = binary_path
        self.model_path = model_path
        self.model_config_path = model_config_path
        self.timeout_seconds = timeout_seconds

    async def synthesize(self, text: str, output_path: Path) -> Path:
        _validate_text(text)
        self._validate_artifacts()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        args = [
            str(self.binary_path),
            "-m",
            str(self.model_path),
            "-f",
            str(output_path),
        ]
        if self.model_config_path is not None:
            args.extend(["-c", str(self.model_config_path)])
        args.extend(["--", text])

        try:
            process = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except (OSError, ValueError) as exc:
            raise TTSUnavailableError(f"Unable to start Piper: {exc}") from exc

        try:
            _stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=self.timeout_seconds
            )
        except asyncio.CancelledError:
            if process.returncode is None:
                process.kill()
                await process.wait()
            raise
        except TimeoutError as exc:
            if process.returncode is None:
                process.kill()
                await process.wait()
            raise TTSSynthesisError(
                f"Piper exceeded timeout of {self.timeout_seconds:g} seconds"
            ) from exc

        if process.returncode != 0:
            detail = stderr.decode("utf-8", errors="replace").strip()
            raise TTSSynthesisError(
                f"Piper exited with code {process.returncode}: {detail or 'no stderr'}"
            )
        return validate_wav(output_path)

    def _validate_artifacts(self) -> None:
        missing = [
            str(path)
            for path in (self.binary_path, self.model_path, self.model_config_path)
            if path is not None and not path.is_file()
        ]
        if missing:
            raise TTSUnavailableError(
                "Missing Piper artifact(s): " + ", ".join(missing)
            )


def validate_wav(path: Path) -> Path:
    """Validate that ``path`` is a readable WAV containing audio frames."""

    if not path.is_file() or path.stat().st_size <= 44:
        raise TTSInvalidOutputError(f"WAV is missing or empty: {path}")
    try:
        with wave.open(str(path), "rb") as wav_file:
            valid = (
                wav_file.getnchannels() > 0
                and wav_file.getsampwidth() > 0
                and wav_file.getframerate() > 0
                and wav_file.getnframes() > 0
            )
    except (OSError, EOFError, wave.Error) as exc:
        raise TTSInvalidOutputError(f"Invalid WAV {path}: {exc}") from exc
    if not valid:
        raise TTSInvalidOutputError(f"WAV has invalid audio parameters: {path}")
    return path


def _validate_text(text: object) -> None:
    if not isinstance(text, str) or not text.strip():
        raise TTSSynthesisError("TTS input text must be a non-empty string")
