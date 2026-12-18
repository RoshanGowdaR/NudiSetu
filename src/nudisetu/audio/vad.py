"""Real-time Voice Activity Detection (WebRTC VAD) state machine for NudiSetu.

Processes canonical 20 ms 16 kHz mono PCM S16LE payloads (640 bytes) and emits
debounced SILENCE -> SPEECH -> SILENCE state transitions without storing audio
to disk or databases.
"""

from collections import deque
import datetime
import logging
from typing import Callable, Deque, Optional, Union
import webrtcvad

from nudisetu.audio.constants import (
    AUDIO_FRAME_DURATION_MS,
    AUDIO_PAYLOAD_BYTES,
    AUDIO_SAMPLE_RATE,
    ERR_INCORRECT_PAYLOAD_LENGTH,
    VAD_DEFAULT_AGGRESSIVENESS,
    VAD_DEFAULT_END_SILENCE_FRAMES,
    VAD_DEFAULT_PRE_ROLL_FRAMES,
    VAD_DEFAULT_START_THRESHOLD,
    VAD_DEFAULT_START_WINDOW_FRAMES,
    VAD_STATE_SILENCE,
    VAD_STATE_SPEECH,
)
from nudisetu.audio.frame import AudioFrameValidationError
from nudisetu.audio.schemas import SpeechEndedMessage, SpeechStartedMessage

logger = logging.getLogger("nudisetu.audio.vad")

VadDetectorFn = Callable[[bytes, int], bool]
VadEventMessage = Union[SpeechStartedMessage, SpeechEndedMessage]


class VoiceActivityDetector:
    """Debounced WebRTC VAD processor implementing a SILENCE -> SPEECH -> SILENCE state machine.

    Only accepts canonical 640-byte 20 ms 16 kHz mono PCM S16LE payloads (without the
    8-byte WebSocket binary frame header).
    """

    def __init__(
        self,
        session_id: str,
        enabled: bool = True,
        aggressiveness: int = VAD_DEFAULT_AGGRESSIVENESS,
        start_window_frames: int = VAD_DEFAULT_START_WINDOW_FRAMES,
        start_threshold: int = VAD_DEFAULT_START_THRESHOLD,
        end_silence_frames: int = VAD_DEFAULT_END_SILENCE_FRAMES,
        pre_roll_frames: int = VAD_DEFAULT_PRE_ROLL_FRAMES,
        detector: Optional[VadDetectorFn] = None,
    ):
        if isinstance(aggressiveness, bool) or not isinstance(aggressiveness, int) or not (0 <= aggressiveness <= 3):
            raise ValueError(
                f"WebRTC VAD aggressiveness must be an integer between 0 and 3, got {aggressiveness!r}"
            )
        if start_window_frames < 1:
            raise ValueError("start_window_frames must be >= 1")
        if start_threshold < 1 or start_threshold > start_window_frames:
            raise ValueError(
                f"start_threshold ({start_threshold}) must be between 1 and start_window_frames ({start_window_frames})"
            )
        if end_silence_frames < 1:
            raise ValueError("end_silence_frames must be >= 1")
        if pre_roll_frames < 0:
            raise ValueError("pre_roll_frames must be >= 0")

        self.session_id: str = session_id
        self.enabled: bool = enabled
        self.aggressiveness: int = aggressiveness
        self.start_window_frames: int = start_window_frames
        self.start_threshold: int = start_threshold
        self.end_silence_frames: int = end_silence_frames
        self.pre_roll_frames: int = pre_roll_frames

        if detector is not None:
            self._detector: VadDetectorFn = detector
        else:
            vad_instance = webrtcvad.Vad(aggressiveness)
            self._detector = vad_instance.is_speech

        self.state: str = VAD_STATE_SILENCE
        self._start_window: Deque[bool] = deque(maxlen=start_window_frames)
        self._pre_roll_buffer: Deque[bytes] = deque(maxlen=pre_roll_frames if pre_roll_frames > 0 else None)
        self._silence_streak: int = 0
        self._current_segment_frames: int = 0
        self._last_sequence: int = -1

        self.event_index: int = 0
        self.speech_segments_count: int = 0
        self.total_speech_frames: int = 0

    @property
    def total_speech_duration_ms(self) -> int:
        """Cumulative confirmed speech-active duration across completed segments in ms."""
        return self.total_speech_frames * AUDIO_FRAME_DURATION_MS

    @property
    def pre_roll_count(self) -> int:
        """Current number of frames held in the bounded pre-roll buffer."""
        return len(self._pre_roll_buffer)

    def get_pre_roll_frames(self) -> list[bytes]:
        """Return a copy of bounded pre-roll frames currently buffered."""
        return list(self._pre_roll_buffer)

    def reset(self) -> None:
        """Clear all state windows, counters, and bounded pre-roll buffers."""
        self.state = VAD_STATE_SILENCE
        self._start_window.clear()
        self._pre_roll_buffer.clear()
        self._silence_streak = 0
        self._current_segment_frames = 0

    def process_pcm(self, pcm_data: bytes, sequence_number: int) -> Optional[VadEventMessage]:
        """Evaluate one canonical 640-byte PCM S16LE frame and emit a transition event if any."""
        if not isinstance(pcm_data, (bytes, bytearray)) or len(pcm_data) != AUDIO_PAYLOAD_BYTES:
            actual_len = len(pcm_data) if isinstance(pcm_data, (bytes, bytearray)) else -1
            raise AudioFrameValidationError(
                ERR_INCORRECT_PAYLOAD_LENGTH,
                f"VAD requires exactly {AUDIO_PAYLOAD_BYTES} bytes of 16 kHz mono PCM (20 ms), got {actual_len} bytes.",
            )

        if not self.enabled:
            return None

        pcm_bytes = bytes(pcm_data)
        self._last_sequence = sequence_number
        is_speech = bool(self._detector(pcm_bytes, AUDIO_SAMPLE_RATE))

        if self.state == VAD_STATE_SILENCE:
            if self.pre_roll_frames > 0:
                self._pre_roll_buffer.append(pcm_bytes)

            self._start_window.append(is_speech)
            if sum(1 for decision in self._start_window if decision) >= self.start_threshold:
                self.state = VAD_STATE_SPEECH
                self._silence_streak = 0
                self._current_segment_frames = 1
                self._start_window.clear()
                self.speech_segments_count += 1
                self.event_index += 1

                logger.debug(
                    "Session %s VAD transition SILENCE -> SPEECH (seq=%d, event_index=%d)",
                    self.session_id,
                    sequence_number,
                    self.event_index,
                )
                return SpeechStartedMessage(
                    session_id=self.session_id,
                    sequence_number=sequence_number,
                    event_index=self.event_index,
                    timestamp=datetime.datetime.now(datetime.timezone.utc),
                )
            return None

        # Currently in SPEECH state
        self._current_segment_frames += 1
        if is_speech:
            self._silence_streak = 0
            return None

        self._silence_streak += 1
        if self._silence_streak >= self.end_silence_frames:
            active_frames = max(1, self._current_segment_frames - self._silence_streak)
            self.total_speech_frames += active_frames
            segment_duration_ms = active_frames * AUDIO_FRAME_DURATION_MS

            self.state = VAD_STATE_SILENCE
            self._silence_streak = 0
            self._current_segment_frames = 0
            self._start_window.clear()
            self._pre_roll_buffer.clear()
            self.event_index += 1

            logger.debug(
                "Session %s VAD transition SPEECH -> SILENCE (seq=%d, duration=%dms)",
                self.session_id,
                sequence_number,
                segment_duration_ms,
            )
            return SpeechEndedMessage(
                session_id=self.session_id,
                sequence_number=sequence_number,
                event_index=self.event_index,
                speech_duration_ms=segment_duration_ms,
                total_speech_duration_ms=self.total_speech_duration_ms,
                speech_segments_count=self.speech_segments_count,
                timestamp=datetime.datetime.now(datetime.timezone.utc),
            )

        return None

    def finalize(self, sequence_number: Optional[int] = None) -> Optional[SpeechEndedMessage]:
        """Finalize VAD state on session stop/disconnect, emitting speech_ended if speech was active."""
        if not self.enabled or self.state != VAD_STATE_SPEECH:
            self.reset()
            return None

        active_frames = max(1, self._current_segment_frames - self._silence_streak)
        self.total_speech_frames += active_frames
        segment_duration_ms = active_frames * AUDIO_FRAME_DURATION_MS
        seq = self._last_sequence if sequence_number is None else sequence_number
        self.event_index += 1

        self.reset()
        logger.debug(
            "Session %s VAD finalized active speech on stop (seq=%d, duration=%dms)",
            self.session_id,
            seq,
            segment_duration_ms,
        )
        return SpeechEndedMessage(
            session_id=self.session_id,
            sequence_number=max(0, seq),
            event_index=self.event_index,
            speech_duration_ms=segment_duration_ms,
            total_speech_duration_ms=self.total_speech_duration_ms,
            speech_segments_count=self.speech_segments_count,
            timestamp=datetime.datetime.now(datetime.timezone.utc),
        )
