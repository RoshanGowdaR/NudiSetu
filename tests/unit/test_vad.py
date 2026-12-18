"""Unit tests for WebRTC Voice Activity Detection and state machine."""

import pytest
from pydantic import ValidationError

from nudisetu.audio.constants import (
    AUDIO_PAYLOAD_BYTES,
    ERR_INCORRECT_PAYLOAD_LENGTH,
    VAD_STATE_SILENCE,
    VAD_STATE_SPEECH,
)
from nudisetu.audio.frame import AudioFrameValidationError, pack_audio_frame
from nudisetu.audio.schemas import SpeechEndedMessage, SpeechStartedMessage
from nudisetu.audio.vad import VoiceActivityDetector
from nudisetu.config import Settings


def _seq_detector(decisions: list[bool]):
    """Return a deterministic VAD callable yielding preset boolean decisions per frame."""
    it = iter(decisions)

    def _detect(_pcm: bytes, _sample_rate: int) -> bool:
        return next(it, False)

    return _detect


class TestVadConfigurationAndInitialization:
    """Configuration validation and initialization tests."""

    def test_correct_initialization_defaults(self):
        vad = VoiceActivityDetector(session_id="sess-vad-01")
        assert vad.session_id == "sess-vad-01"
        assert vad.enabled is True
        assert vad.aggressiveness == 1
        assert vad.state == VAD_STATE_SILENCE
        assert vad.speech_segments_count == 0
        assert vad.total_speech_duration_ms == 0
        assert vad.pre_roll_count == 0

    @pytest.mark.parametrize("bad_mode", [-1, 4, 99, True, "1", 1.5])
    def test_unsupported_aggressiveness_rejected(self, bad_mode):
        with pytest.raises(ValueError):
            VoiceActivityDetector(session_id="sess-bad", aggressiveness=bad_mode)

    def test_settings_rejects_invalid_vad_thresholds(self):
        with pytest.raises(ValidationError):
            Settings(vad_start_window_frames=3, vad_start_threshold=4)

        with pytest.raises(ValidationError):
            Settings(vad_aggressiveness=4)


class TestVadFrameInputValidation:
    """Input PCM validation and real webrtcvad execution tests."""

    def test_silence_input_with_real_webrtcvad(self):
        vad = VoiceActivityDetector(session_id="sess-silence", aggressiveness=1)
        silence_pcm = b"\x00\x00" * 320
        for seq in range(30):
            ev = vad.process_pcm(silence_pcm, seq)
            assert ev is None
        assert vad.state == VAD_STATE_SILENCE
        assert vad.speech_segments_count == 0

    def test_valid_20ms_pcm_accepted_without_error(self):
        vad = VoiceActivityDetector(session_id="sess-valid-pcm", aggressiveness=2)
        pcm = b"\x10\x00" * 320
        res = vad.process_pcm(pcm, 0)
        assert res is None or isinstance(res, SpeechStartedMessage)

    def test_invalid_payload_size_and_header_rejected(self):
        vad = VoiceActivityDetector(session_id="sess-bad-len")

        # Empty payload
        with pytest.raises(AudioFrameValidationError) as exc_empty:
            vad.process_pcm(b"", 0)
        assert exc_empty.value.error_code == ERR_INCORRECT_PAYLOAD_LENGTH

        # Short payload (320 bytes instead of 640)
        with pytest.raises(AudioFrameValidationError) as exc_short:
            vad.process_pcm(b"\x00" * 320, 0)
        assert exc_short.value.error_code == ERR_INCORRECT_PAYLOAD_LENGTH

        # Full 648-byte frame (with 8-byte header) must be rejected — header must never enter VAD
        full_wire_frame = pack_audio_frame(0, b"\x00" * AUDIO_PAYLOAD_BYTES)
        with pytest.raises(AudioFrameValidationError) as exc_hdr:
            vad.process_pcm(full_wire_frame, 0)
        assert exc_hdr.value.error_code == ERR_INCORRECT_PAYLOAD_LENGTH

    def test_malformed_non_bytes_rejected(self):
        vad = VoiceActivityDetector(session_id="sess-malformed")
        with pytest.raises(AudioFrameValidationError) as exc_info:
            vad.process_pcm("not-bytes", 0)  # type: ignore[arg-type]
        assert exc_info.value.error_code == ERR_INCORRECT_PAYLOAD_LENGTH


class TestVadStateMachineTransitions:
    """Deterministic state machine tests for SILENCE -> SPEECH -> SILENCE."""

    def test_rolling_start_window_and_threshold(self):
        pcm = b"\x00" * AUDIO_PAYLOAD_BYTES

        # 2/5 positive frames must NOT trigger SPEECH
        vad_below = VoiceActivityDetector(
            session_id="sess-below",
            start_window_frames=5,
            start_threshold=3,
            detector=_seq_detector([True, False, True, False, False]),
        )
        events = [vad_below.process_pcm(pcm, seq) for seq in range(5)]
        assert all(ev is None for ev in events)
        assert vad_below.state == VAD_STATE_SILENCE

        # 3/5 positive frames ([True, False, True, False, True]) MUST trigger SPEECH on frame 4
        vad_at = VoiceActivityDetector(
            session_id="sess-at",
            start_window_frames=5,
            start_threshold=3,
            detector=_seq_detector([True, False, True, False, True]),
        )
        events_at = [vad_at.process_pcm(pcm, seq) for seq in range(5)]
        assert events_at[:4] == [None, None, None, None]
        assert isinstance(events_at[4], SpeechStartedMessage)
        assert events_at[4].sequence_number == 4
        assert events_at[4].event_index == 1
        assert vad_at.state == VAD_STATE_SPEECH

    def test_hangover_prevents_premature_speech_end(self):
        pcm = b"\x00" * AUDIO_PAYLOAD_BYTES
        # 3 speech frames -> 14 silence frames (<15 hangover) -> 1 speech frame -> stays SPEECH
        decisions = [True, True, True] + ([False] * 14) + [True]
        vad = VoiceActivityDetector(
            session_id="sess-hangover",
            start_window_frames=5,
            start_threshold=3,
            end_silence_frames=15,
            detector=_seq_detector(decisions),
        )

        emitted = [vad.process_pcm(pcm, seq) for seq in range(len(decisions))]
        started = [e for e in emitted if isinstance(e, SpeechStartedMessage)]
        ended = [e for e in emitted if isinstance(e, SpeechEndedMessage)]

        assert len(started) == 1
        assert len(ended) == 0
        assert vad.state == VAD_STATE_SPEECH

    def test_end_of_speech_transition_and_no_duplicate_events(self):
        pcm = b"\x00" * AUDIO_PAYLOAD_BYTES
        # 5 speech frames (triggers at seq 2) + 15 silence frames (ends at seq 19) + 10 extra silence
        decisions = ([True] * 5) + ([False] * 25)
        vad = VoiceActivityDetector(
            session_id="sess-end",
            start_window_frames=5,
            start_threshold=3,
            end_silence_frames=15,
            detector=_seq_detector(decisions),
        )

        emitted = [vad.process_pcm(pcm, seq) for seq in range(len(decisions))]
        started = [e for e in emitted if isinstance(e, SpeechStartedMessage)]
        ended = [e for e in emitted if isinstance(e, SpeechEndedMessage)]

        assert len(started) == 1
        assert len(ended) == 1
        assert started[0].sequence_number == 2
        assert ended[0].sequence_number == 19
        assert ended[0].speech_segments_count == 1
        assert ended[0].speech_duration_ms == 60  # 3 active frames in SPEECH state before hangover
        assert ended[0].total_speech_duration_ms == 60
        assert vad.state == VAD_STATE_SILENCE

    def test_stop_while_speech_active_and_session_reset(self):
        pcm = b"\x00" * AUDIO_PAYLOAD_BYTES
        decisions = [True, True, True, True, True]
        vad = VoiceActivityDetector(
            session_id="sess-stop-active",
            start_window_frames=5,
            start_threshold=3,
            end_silence_frames=15,
            pre_roll_frames=4,
            detector=_seq_detector(decisions),
        )

        for seq in range(5):
            vad.process_pcm(pcm, seq)
        assert vad.state == VAD_STATE_SPEECH

        final_ev = vad.finalize()
        assert isinstance(final_ev, SpeechEndedMessage)
        assert final_ev.speech_segments_count == 1
        assert final_ev.speech_duration_ms == 60
        assert vad.state == VAD_STATE_SILENCE
        assert vad.pre_roll_count == 0

    def test_pre_roll_buffer_is_bounded_and_cleared_on_reset(self):
        pcm = b"\x01" * AUDIO_PAYLOAD_BYTES
        vad = VoiceActivityDetector(
            session_id="sess-preroll",
            pre_roll_frames=3,
            detector=_seq_detector([False] * 10),
        )

        for seq in range(10):
            vad.process_pcm(pcm, seq)

        assert vad.pre_roll_count == 3
        assert len(vad.get_pre_roll_frames()) == 3

        vad.reset()
        assert vad.pre_roll_count == 0
        assert vad.state == VAD_STATE_SILENCE
