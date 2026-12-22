"""Unit tests for STT provider interface, async runner, timeouts, defaults, and privacy invariants."""

import asyncio
import logging
import time
import pytest

from nudisetu.config import Settings
from nudisetu.stt.provider import (
    AsyncSTTRunner,
    DisabledSTTProvider,
    STTError,
    STTInputValidationError,
    STTProvider,
    STTTimeoutError,
    STTUnavailableError,
    TranscriptionResult,
    validate_pcm_input,
)


class _FakeSTTProvider(STTProvider):
    def __init__(self, text: str = "fake transcript", delay_s: float = 0.0, available: bool = True, fail: bool = False):
        self._text = text
        self._delay_s = delay_s
        self._available = available
        self._fail = fail
        self.calls: int = 0

    @property
    def name(self) -> str:
        return "fake_stt"

    def is_available(self) -> bool:
        return self._available

    def transcribe_sync(self, pcm_audio: bytes, sample_rate: int = 16000, language_hint=None) -> TranscriptionResult:
        self.calls += 1
        if self._delay_s > 0:
            time.sleep(self._delay_s)
        if self._fail:
            raise RuntimeError("sensitive internal detail should not leak")
        return TranscriptionResult(
            text=self._text,
            language=language_hint,
            latency_ms=12.5,
            provider_name=self.name,
            audio_duration_ms=(len(pcm_audio) / 2 / sample_rate) * 1000.0,
            is_experimental=True,
        )


def _valid_pcm(duration_ms: int = 1000, sample_rate: int = 16000) -> bytes:
    samples = int(sample_rate * (duration_ms / 1000.0))
    return b"\x00\x00" * samples


class TestSTTDefaultsAndValidation:
    def test_stt_feature_flag_disabled_by_default(self):
        cfg = Settings()
        assert cfg.stt_enabled is False
        assert cfg.stt_provider == "disabled"
        assert cfg.stt_timeout_seconds > 0

    def test_disabled_provider_reports_unavailable(self):
        provider = DisabledSTTProvider()
        assert provider.name == "disabled"
        assert provider.is_available() is False
        with pytest.raises(STTUnavailableError):
            provider.transcribe_sync(_valid_pcm(200))

    def test_validate_pcm_input_checks(self):
        assert validate_pcm_input(_valid_pcm(500)) == pytest.approx(500.0)
        with pytest.raises(STTInputValidationError, match="empty"):
            validate_pcm_input(b"")
        with pytest.raises(STTInputValidationError, match="sample rate"):
            validate_pcm_input(_valid_pcm(200), sample_rate=8000)
        with pytest.raises(STTInputValidationError, match="multiple of 2"):
            validate_pcm_input(b"\x00\x01\x02")
        with pytest.raises(STTInputValidationError, match="exceeds maximum"):
            validate_pcm_input(_valid_pcm(2000), max_duration_seconds=1.0)


class TestAsyncSTTRunner:
    async def test_runner_disabled_by_default_blocks_execution(self):
        fake = _FakeSTTProvider()
        runner = AsyncSTTRunner(provider=fake, enabled=False)
        with pytest.raises(STTUnavailableError):
            await runner.transcribe(_valid_pcm(200))
        assert fake.calls == 0

    async def test_runner_unavailable_provider_raises(self):
        fake = _FakeSTTProvider(available=False)
        runner = AsyncSTTRunner(provider=fake, enabled=True)
        with pytest.raises(STTUnavailableError):
            await runner.transcribe(_valid_pcm(200))
        assert fake.calls == 0

    async def test_runner_executes_async_without_blocking_event_loop(self):
        fake = _FakeSTTProvider(text="secret sample words", delay_s=0.05)
        runner = AsyncSTTRunner(provider=fake, enabled=True, timeout_seconds=2.0)

        loop_ticks = 0

        async def _ticker():
            nonlocal loop_ticks
            for _ in range(3):
                await asyncio.sleep(0.01)
                loop_ticks += 1

        res, _ = await asyncio.gather(
            runner.transcribe(_valid_pcm(500), language_hint="kn"),
            _ticker(),
        )
        assert res.text == "secret sample words"
        assert res.is_experimental is True
        assert res.language == "kn"
        assert loop_ticks == 3

    async def test_runner_enforces_timeout(self):
        fake = _FakeSTTProvider(delay_s=0.3)
        runner = AsyncSTTRunner(provider=fake, enabled=True, timeout_seconds=0.05)
        with pytest.raises(STTTimeoutError):
            await runner.transcribe(_valid_pcm(200))

    async def test_runner_wraps_provider_failure_safely(self):
        fake = _FakeSTTProvider(fail=True)
        runner = AsyncSTTRunner(provider=fake, enabled=True, timeout_seconds=2.0)
        with pytest.raises(STTError, match="RuntimeError") as exc_info:
            await runner.transcribe(_valid_pcm(200))
        assert "sensitive internal detail" not in str(exc_info.value)

    async def test_runner_never_logs_transcript_text(self, caplog):
        caplog.set_level(logging.INFO, logger="nudisetu.stt.provider")
        secret_phrase = "CONFIDENTIAL_CUSTOMER_UTTERANCE_12345"
        fake = _FakeSTTProvider(text=secret_phrase)
        runner = AsyncSTTRunner(provider=fake, enabled=True, timeout_seconds=2.0)
        result = await runner.transcribe(_valid_pcm(400), language_hint="en")
        assert result.text == secret_phrase
        assert secret_phrase not in caplog.text
        assert "STT completed" in caplog.text
