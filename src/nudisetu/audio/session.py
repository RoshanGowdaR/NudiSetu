"""Audio session state, transport metrics, and bounded frame buffering."""

from collections import deque
import datetime
import logging
from typing import Deque, Optional
import uuid

from nudisetu.audio.constants import (
    AUDIO_FRAME_DURATION_MS,
    AUDIO_HEADER_BYTES,
    DEFAULT_ACK_INTERVAL_FRAMES,
    ERR_AUDIO_BEFORE_HANDSHAKE,
    ERR_SESSION_TIMEOUT,
    ERR_UNEXPECTED_SEQUENCE,
    MAX_FRAME_BUFFER_CAPACITY,
    MAX_SESSION_DURATION_SECONDS,
)
from nudisetu.audio.frame import AudioFrame, AudioFrameValidationError
from nudisetu.audio.schemas import AudioAckMessage, SessionStoppedMessage, SpeechEndedMessage
from nudisetu.audio.vad import VadEventMessage, VoiceActivityDetector

logger = logging.getLogger("nudisetu.audio.session")


class AudioSessionState:
    """Manages active streaming audio transport lifecycle and sequence tracking in memory.
    
    Guarantees bounded in-memory buffering without retaining unbounded raw audio.
    """

    def __init__(
        self,
        session_id: Optional[str] = None,
        ack_interval: int = DEFAULT_ACK_INTERVAL_FRAMES,
        buffer_capacity: int = MAX_FRAME_BUFFER_CAPACITY,
        max_duration_seconds: int = MAX_SESSION_DURATION_SECONDS,
        vad: Optional[VoiceActivityDetector] = None,
    ):
        self.session_id: str = session_id or str(uuid.uuid4())
        self.ack_interval: int = ack_interval
        self.buffer_capacity: int = buffer_capacity
        self.max_duration_seconds: int = max_duration_seconds
        self.vad: Optional[VoiceActivityDetector] = vad

        self.is_initialized: bool = False
        self.is_active: bool = False

        self.started_at: datetime.datetime = datetime.datetime.now(datetime.timezone.utc)
        self.stopped_at: Optional[datetime.datetime] = None
        self.last_frame_at: Optional[datetime.datetime] = None

        self.expected_sequence: int = 0
        self.frames_received: int = 0
        self.total_payload_bytes: int = 0

        # Bounded frame buffer: stores recent AudioFrame metadata and PCM samples for down-stream consumers
        self.frame_buffer: Deque[AudioFrame] = deque(maxlen=buffer_capacity)

    def initialize(self, session_id: Optional[str] = None) -> None:
        """Mark session initialized upon successful control handshake."""
        if session_id:
            self.session_id = session_id
        if self.vad is not None:
            self.vad.session_id = self.session_id
            self.vad.reset()
        self.is_initialized = True
        self.is_active = True
        self.expected_sequence = 0
        self.started_at = datetime.datetime.now(datetime.timezone.utc)
        logger.info("Audio session %s initialized and active", self.session_id)

    def remaining_seconds(self, now: Optional[datetime.datetime] = None) -> float:
        """Return remaining allowed session duration in seconds."""
        current = now or datetime.datetime.now(datetime.timezone.utc)
        elapsed = (current - self.started_at).total_seconds()
        return max(0.0, float(self.max_duration_seconds) - elapsed)

    def check_duration_limit(self, now: Optional[datetime.datetime] = None) -> None:
        """Raise AudioFrameValidationError if session exceeded max allowed duration."""
        if self.max_duration_seconds <= 0:
            return
        if self.remaining_seconds(now) <= 0.0:
            raise AudioFrameValidationError(
                ERR_SESSION_TIMEOUT,
                f"Audio session exceeded maximum allowed duration of {self.max_duration_seconds} seconds.",
            )

    def process_frame(self, frame: AudioFrame) -> Optional[AudioAckMessage]:
        """Validate sequence order, record frame metrics, and optionally generate transport acknowledgement."""
        if not self.is_initialized or not self.is_active:
            raise AudioFrameValidationError(
                ERR_AUDIO_BEFORE_HANDSHAKE,
                "Binary audio frame received before successful session initialization.",
            )

        now = datetime.datetime.now(datetime.timezone.utc)
        self.check_duration_limit(now)

        # Strict contiguous sequence validation starting at 0
        if frame.sequence_number != self.expected_sequence:
            msg = (
                f"Unexpected frame sequence number {frame.sequence_number}. "
                f"Expected sequence number was {self.expected_sequence}."
            )
            logger.warning("Session %s sequence error: %s", self.session_id, msg)
            raise AudioFrameValidationError(ERR_UNEXPECTED_SEQUENCE, msg)
        self.expected_sequence += 1

        self.frames_received += 1
        self.total_payload_bytes += frame.payload_bytes
        self.last_frame_at = now

        # Bounded accumulation (drops oldest frames automatically if not consumed)
        self.frame_buffer.append(frame)

        # Acknowledge the very first frame immediately, and then every ack_interval frames
        if self.frames_received == 1 or (self.frames_received % self.ack_interval == 0):
            duration_ms = self.frames_received * AUDIO_FRAME_DURATION_MS
            return AudioAckMessage(
                session_id=self.session_id,
                sequence_number=frame.sequence_number,
                frames_received=self.frames_received,
                total_bytes_received=self.total_payload_bytes + (self.frames_received * AUDIO_HEADER_BYTES),
                duration_ms=duration_ms,
                timestamp=self.last_frame_at,
            )

        return None

    def process_vad(self, frame: AudioFrame) -> Optional[VadEventMessage]:
        """Run Voice Activity Detection on a validated AudioFrame's PCM payload."""
        if self.vad is None:
            return None
        return self.vad.process_pcm(frame.pcm_data, frame.sequence_number)

    def finalize_vad(self) -> Optional[SpeechEndedMessage]:
        """Finalize VAD state on stop/disconnect, flushing active speech_ended if needed."""
        if self.vad is None:
            return None
        last_seq = self.expected_sequence - 1 if self.expected_sequence > 0 else 0
        return self.vad.finalize(sequence_number=last_seq)

    def stop(self) -> SessionStoppedMessage:
        """Gracefully transition session to stopped state, purge buffered audio, and produce summary."""
        self.is_active = False
        self.stopped_at = datetime.datetime.now(datetime.timezone.utc)
        self.frame_buffer.clear()
        if self.vad is not None:
            self.vad.reset()
        total_duration_ms = self.frames_received * AUDIO_FRAME_DURATION_MS
        total_wire_bytes = self.total_payload_bytes + (self.frames_received * AUDIO_HEADER_BYTES)

        logger.info(
            "Audio session %s stopped (frames=%d, bytes=%d, duration=%dms)",
            self.session_id,
            self.frames_received,
            self.total_payload_bytes,
            total_duration_ms,
        )

        return SessionStoppedMessage(
            session_id=self.session_id,
            total_frames_received=self.frames_received,
            total_bytes_received=total_wire_bytes,
            total_duration_ms=total_duration_ms,
        )
