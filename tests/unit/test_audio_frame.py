"""Unit tests for audio frame packing, parsing, validation, and session state tracking."""

import struct
import pytest

from nudisetu.audio.constants import (
    AUDIO_HEADER_BYTES,
    AUDIO_HEADER_FORMAT,
    AUDIO_PAYLOAD_BYTES,
    AUDIO_SAMPLES_PER_FRAME,
    AUDIO_TOTAL_FRAME_BYTES,
    ERR_AUDIO_BEFORE_HANDSHAKE,
    ERR_INCORRECT_PAYLOAD_LENGTH,
    ERR_INCORRECT_SAMPLE_COUNT,
    ERR_INVALID_FRAME_HEADER,
    ERR_OVERSIZED_FRAME,
    ERR_UNEXPECTED_SEQUENCE,
)
from nudisetu.audio.frame import (
    AudioFrame,
    AudioFrameValidationError,
    pack_audio_frame,
    parse_audio_frame,
)
from nudisetu.audio.session import AudioSessionState


class TestAudioFramePackingAndParsing:
    """Tests for binary audio frame packing and parsing."""

    def test_valid_frame_pack_and_parse(self):
        """Test round-trip packing and parsing of a canonical 20 ms 16 kHz mono frame."""
        sequence = 0
        sample_count = 320
        # 320 samples * 2 bytes = 640 bytes PCM S16LE
        pcm_samples = b"\x00\x00" * sample_count
        packed = pack_audio_frame(sequence_number=sequence, pcm_data=pcm_samples)

        assert len(packed) == AUDIO_TOTAL_FRAME_BYTES  # 648 bytes

        frame = parse_audio_frame(packed)
        assert isinstance(frame, AudioFrame)
        assert frame.sequence_number == 0
        assert frame.sample_count == 320
        assert frame.payload_bytes == 640
        assert frame.pcm_data == pcm_samples

    def test_reject_oversized_frame(self):
        """Frames exceeding the maximum limit must be rejected."""
        oversized_data = b"\x00" * 2048
        with pytest.raises(AudioFrameValidationError) as exc_info:
            parse_audio_frame(oversized_data)
        assert exc_info.value.error_code == ERR_OVERSIZED_FRAME

    def test_reject_short_header(self):
        """Frames shorter than the 8-byte header (including empty) must be rejected."""
        for short_data in (b"", b"\x00" * 7):
            with pytest.raises(AudioFrameValidationError) as exc_info:
                parse_audio_frame(short_data)
            assert exc_info.value.error_code == ERR_INVALID_FRAME_HEADER

    def test_reject_oversized_within_buffer_but_wrong_payload(self):
        """Frames between 649 and 1024 bytes must be rejected as incorrect payload length."""
        header = struct.pack(AUDIO_HEADER_FORMAT, 0, 320)
        invalid_len = header + (b"\x00" * 700)
        with pytest.raises(AudioFrameValidationError) as exc_info:
            parse_audio_frame(invalid_len)
        assert exc_info.value.error_code == ERR_INCORRECT_PAYLOAD_LENGTH

    def test_reject_incorrect_payload_length(self):
        """Frames with non-canonical total byte counts must be rejected."""
        # 8-byte header + 600 bytes payload = 608 bytes (not 648)
        header = struct.pack(AUDIO_HEADER_FORMAT, 0, 320)
        invalid_len = header + (b"\x00" * 600)
        with pytest.raises(AudioFrameValidationError) as exc_info:
            parse_audio_frame(invalid_len)
        assert exc_info.value.error_code == ERR_INCORRECT_PAYLOAD_LENGTH

    def test_reject_incorrect_sample_count(self):
        """Frames declaring incorrect sample counts in header must be rejected."""
        # 8-byte header claiming 160 samples, but total size 648 bytes
        header = struct.pack(AUDIO_HEADER_FORMAT, 0, 160)
        payload = b"\x00" * AUDIO_PAYLOAD_BYTES
        frame_bytes = header + payload
        with pytest.raises(AudioFrameValidationError) as exc_info:
            parse_audio_frame(frame_bytes)
        assert exc_info.value.error_code == ERR_INCORRECT_SAMPLE_COUNT


class TestAudioSessionState:
    """Tests for in-memory audio session state and monotonic sequence ordering."""

    def test_session_state_lifecycle_and_acks(self):
        """Verify initialization, first frame ack, ack interval, and stop summary."""
        session = AudioSessionState(session_id="test-session-123", ack_interval=25)
        session.initialize()
        assert session.is_initialized is True
        assert session.is_active is True

        pcm = b"\x00\x00" * 320

        # Frame 0: first frame must trigger an immediate ack
        frame_0 = AudioFrame(sequence_number=0, sample_count=320, pcm_data=pcm)
        ack_0 = session.process_frame(frame_0)
        assert ack_0 is not None
        assert ack_0.sequence_number == 0
        assert ack_0.frames_received == 1

        # Frame 1 to 23: should not trigger an ack
        for seq in range(1, 24):
            frame = AudioFrame(sequence_number=seq, sample_count=320, pcm_data=pcm)
            ack = session.process_frame(frame)
            assert ack is None

        # Frame 24 (25th frame overall): must trigger ack_interval ack
        frame_24 = AudioFrame(sequence_number=24, sample_count=320, pcm_data=pcm)
        ack_25 = session.process_frame(frame_24)
        assert ack_25 is not None
        assert ack_25.sequence_number == 24
        assert ack_25.frames_received == 25
        assert ack_25.duration_ms == 500  # 25 * 20 ms = 500 ms

        # Graceful stop
        stopped = session.stop()
        assert session.is_active is False
        assert stopped.total_frames_received == 25
        assert stopped.total_duration_ms == 500

    def test_reject_audio_before_handshake(self):
        """Audio session must reject frames if not initialized."""
        session = AudioSessionState(session_id="uninitialized-session")
        frame = AudioFrame(sequence_number=0, sample_count=320, pcm_data=b"\x00" * 640)
        with pytest.raises(AudioFrameValidationError) as exc_info:
            session.process_frame(frame)
        assert exc_info.value.error_code == ERR_AUDIO_BEFORE_HANDSHAKE

    def test_reject_out_of_order_sequence(self):
        """Frames arriving out of sequence must trigger an error."""
        session = AudioSessionState(session_id="sequence-test")
        session.initialize()
        pcm = b"\x00\x00" * 320

        # Send sequence 0
        session.process_frame(AudioFrame(sequence_number=0, sample_count=320, pcm_data=pcm))

        # Send sequence 2 (skipping 1)
        with pytest.raises(AudioFrameValidationError) as exc_info:
            session.process_frame(AudioFrame(sequence_number=2, sample_count=320, pcm_data=pcm))
        assert exc_info.value.error_code == ERR_UNEXPECTED_SEQUENCE

    def test_reject_non_zero_initial_sequence(self):
        """First frame with non-zero sequence number must be rejected."""
        session = AudioSessionState(session_id="initial-seq-test")
        session.initialize()
        pcm = b"\x00\x00" * 320
        with pytest.raises(AudioFrameValidationError) as exc_info:
            session.process_frame(AudioFrame(sequence_number=1, sample_count=320, pcm_data=pcm))
        assert exc_info.value.error_code == ERR_UNEXPECTED_SEQUENCE

    def test_bounded_frame_buffering_and_stop_cleanup(self):
        """Bounded frame buffer must not exceed capacity and must clear on stop."""
        capacity = 10
        session = AudioSessionState(
            session_id="buffer-cap-test",
            buffer_capacity=capacity,
        )
        session.initialize()
        pcm = b"\x00\x00" * 320

        for seq in range(30):
            session.process_frame(AudioFrame(sequence_number=seq, sample_count=320, pcm_data=pcm))

        assert len(session.frame_buffer) == capacity
        # Oldest kept frame should be sequence 20, newest should be 29
        assert session.frame_buffer[0].sequence_number == 20
        assert session.frame_buffer[-1].sequence_number == 29

        session.stop()
        assert len(session.frame_buffer) == 0

    def test_session_duration_limit_enforced(self):
        """Session exceeding configured max_duration_seconds must raise SESSION_TIMEOUT."""
        import datetime
        from nudisetu.audio.constants import ERR_SESSION_TIMEOUT

        session = AudioSessionState(session_id="timeout-test", max_duration_seconds=5)
        session.initialize()
        session.started_at = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=6)

        with pytest.raises(AudioFrameValidationError) as exc_info:
            session.process_frame(AudioFrame(sequence_number=0, sample_count=320, pcm_data=b"\x00" * 640))
        assert exc_info.value.error_code == ERR_SESSION_TIMEOUT
