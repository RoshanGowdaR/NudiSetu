"""Modular local STT provider interface and safe async execution wrapper.

Privacy & safety invariants:
- Never persists raw PCM audio to disk or database.
- Never persists verbatim transcripts to PostgreSQL or application logs.
- Executes inference off the FastAPI event loop via asyncio.to_thread with timeout.
- Disabled by default; never alters deterministic loan qualification logic.
"""

from abc import ABC, abstractmethod
import asyncio
from dataclasses import dataclass
import logging
import time
from typing import Optional

from nudisetu.audio.constants import AUDIO_BYTES_PER_SAMPLE, AUDIO_SAMPLE_RATE

logger = logging.getLogger("nudisetu.stt.provider")

DEFAULT_MAX_UTTERANCE_SECONDS = 30.0
DEFAULT_STT_TIMEOUT_SECONDS = 15.0


class STTError(RuntimeError):
    """Base error for speech-to-text failures."""


class STTUnavailableError(STTError):
    """Raised when STT is disabled or the requested local provider is unavailable."""


class STTTimeoutError(STTError):
    """Raised when STT inference exceeds the configured timeout."""


class STTInputValidationError(STTError):
    """Raised when audio payload does not satisfy canonical input invariants."""


@dataclass(frozen=True)
class TranscriptionResult:
    """In-memory ephemeral transcription output (never persisted by this layer)."""

    text: str
    language: Optional[str]
    latency_ms: float
    provider_name: str
    audio_duration_ms: float
    is_experimental: bool = True


def validate_pcm_input(
    pcm_audio: bytes,
    sample_rate: int = AUDIO_SAMPLE_RATE,
    max_duration_seconds: float = DEFAULT_MAX_UTTERANCE_SECONDS,
) -> float:
    """Validate 16-bit mono PCM audio input and return duration in milliseconds."""
    if not isinstance(pcm_audio, (bytes, bytearray)):
        raise STTInputValidationError("pcm_audio must be bytes or bytearray.")
    if sample_rate != AUDIO_SAMPLE_RATE:
        raise STTInputValidationError(
            f"Unsupported sample rate {sample_rate} Hz; expected {AUDIO_SAMPLE_RATE} Hz."
        )
    if len(pcm_audio) == 0:
        raise STTInputValidationError("pcm_audio payload is empty.")
    if len(pcm_audio) % AUDIO_BYTES_PER_SAMPLE != 0:
        raise STTInputValidationError(
            f"pcm_audio byte length ({len(pcm_audio)}) must be a multiple of {AUDIO_BYTES_PER_SAMPLE}."
        )
    num_samples = len(pcm_audio) // AUDIO_BYTES_PER_SAMPLE
    duration_seconds = num_samples / float(sample_rate)
    if duration_seconds > max_duration_seconds:
        raise STTInputValidationError(
            f"pcm_audio duration ({duration_seconds:.2f}s) exceeds maximum allowed {max_duration_seconds:.2f}s."
        )
    return duration_seconds * 1000.0


class STTProvider(ABC):
    """Abstract interface for interchangeable local STT backends."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable identifier of the STT backend."""

    @abstractmethod
    def is_available(self) -> bool:
        """Return True only when the local runtime and weights are ready."""

    @abstractmethod
    def transcribe_sync(
        self,
        pcm_audio: bytes,
        sample_rate: int = AUDIO_SAMPLE_RATE,
        language_hint: Optional[str] = None,
    ) -> TranscriptionResult:
        """Execute synchronous local transcription on validated in-memory PCM S16LE bytes."""


class DisabledSTTProvider(STTProvider):
    """Default safe no-op provider used when experimental STT is disabled."""

    @property
    def name(self) -> str:
        return "disabled"

    def is_available(self) -> bool:
        return False

    def transcribe_sync(
        self,
        pcm_audio: bytes,
        sample_rate: int = AUDIO_SAMPLE_RATE,
        language_hint: Optional[str] = None,
    ) -> TranscriptionResult:
        raise STTUnavailableError("Experimental local STT is disabled by configuration.")


class AsyncSTTRunner:
    """Runs synchronous STT providers off the event loop with validation, timeout, and zero transcript logging."""

    def __init__(
        self,
        provider: Optional[STTProvider] = None,
        enabled: bool = False,
        timeout_seconds: float = DEFAULT_STT_TIMEOUT_SECONDS,
        max_duration_seconds: float = DEFAULT_MAX_UTTERANCE_SECONDS,
    ) -> None:
        self._provider: STTProvider = provider if provider is not None else DisabledSTTProvider()
        self.enabled: bool = enabled
        self.timeout_seconds: float = timeout_seconds
        self.max_duration_seconds: float = max_duration_seconds

    @property
    def provider_name(self) -> str:
        return self._provider.name

    async def transcribe(
        self,
        pcm_audio: bytes,
        sample_rate: int = AUDIO_SAMPLE_RATE,
        language_hint: Optional[str] = None,
    ) -> TranscriptionResult:
        """Validate PCM input and run local STT asynchronously with strict timeout & privacy guarantees."""
        if not self.enabled:
            raise STTUnavailableError("STT feature flag is disabled.")
        if not self._provider.is_available():
            raise STTUnavailableError(f"STT provider '{self._provider.name}' is unavailable.")

        duration_ms = validate_pcm_input(
            pcm_audio,
            sample_rate=sample_rate,
            max_duration_seconds=self.max_duration_seconds,
        )
        pcm_bytes = bytes(pcm_audio)

        start = time.perf_counter()
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(
                    self._provider.transcribe_sync,
                    pcm_bytes,
                    sample_rate,
                    language_hint,
                ),
                timeout=self.timeout_seconds,
            )
        except asyncio.TimeoutError as exc:
            logger.warning(
                "STT timeout (provider=%s, audio_ms=%.1f, timeout_s=%.2f)",
                self._provider.name,
                duration_ms,
                self.timeout_seconds,
            )
            raise STTTimeoutError(
                f"STT provider '{self._provider.name}' exceeded {self.timeout_seconds:.2f}s timeout."
            ) from exc
        except STTError:
            raise
        except Exception as exc:
            logger.warning(
                "STT failure (provider=%s, audio_ms=%.1f, error_type=%s)",
                self._provider.name,
                duration_ms,
                type(exc).__name__,
            )
            raise STTError(f"STT provider '{self._provider.name}' failed: {type(exc).__name__}") from exc

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        # Privacy invariant: NEVER log result.text or pcm_bytes.
        logger.info(
            "STT completed (provider=%s, audio_ms=%.1f, latency_ms=%.1f, chars=%d, experimental=%s)",
            result.provider_name,
            duration_ms,
            result.latency_ms if result.latency_ms >= 0 else elapsed_ms,
            len(result.text),
            result.is_experimental,
        )
        return result
