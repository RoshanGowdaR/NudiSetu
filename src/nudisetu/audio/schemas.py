"""Pydantic schemas for WebSocket audio transport protocol control messages."""

import datetime
from typing import Any, Dict, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from nudisetu.audio.constants import (
    AUDIO_CHANNELS,
    AUDIO_ENCODING,
    AUDIO_FRAME_DURATION_MS,
    AUDIO_HEADER_BYTES,
    AUDIO_PAYLOAD_BYTES,
    AUDIO_PROTOCOL_VERSION,
    AUDIO_SAMPLES_PER_FRAME,
    AUDIO_SAMPLE_RATE,
    AUDIO_TOTAL_FRAME_BYTES,
    MSG_ACK,
    MSG_ERROR,
    MSG_SESSION_READY,
    MSG_SESSION_START,
    MSG_SESSION_STOP,
    MSG_SESSION_STOPPED,
    MSG_SPEECH_ENDED,
    MSG_SPEECH_STARTED,
)


class SessionStartMessage(BaseModel):
    """Client handshake message initiating an audio streaming session."""

    model_config = ConfigDict(extra="ignore")

    type: Literal[MSG_SESSION_START] = MSG_SESSION_START
    protocol_version: str = Field(
        ..., description="Protocol version, must match AUDIO_PROTOCOL_VERSION"
    )
    session_id: Optional[str] = Field(
        default=None, description="Optional client-generated session UUID (server generates UUID4 if omitted)"
    )

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        stripped = v.strip()
        if not stripped:
            return None
        if len(stripped) > 64:
            raise ValueError("session_id must not exceed 64 characters.")
        return stripped
    sample_rate: int = Field(
        ..., description="Audio sample rate in Hz (must be 16000)"
    )
    channels: int = Field(
        ..., description="Audio channel count (must be 1 for mono)"
    )
    encoding: str = Field(
        ..., description="Audio sample encoding (must be pcm_s16le)"
    )
    frame_duration_ms: int = Field(
        ..., description="Audio frame duration in milliseconds (must be 20)"
    )

    @field_validator("protocol_version")
    @classmethod
    def validate_protocol_version(cls, v: str) -> str:
        if v != AUDIO_PROTOCOL_VERSION:
            raise ValueError(
                f"Unsupported protocol version '{v}'. Supported version is '{AUDIO_PROTOCOL_VERSION}'."
            )
        return v

    @field_validator("sample_rate")
    @classmethod
    def validate_sample_rate(cls, v: int) -> int:
        if v != AUDIO_SAMPLE_RATE:
            raise ValueError(
                f"Unsupported sample rate {v} Hz. Supported sample rate is {AUDIO_SAMPLE_RATE} Hz."
            )
        return v

    @field_validator("channels")
    @classmethod
    def validate_channels(cls, v: int) -> int:
        if v != AUDIO_CHANNELS:
            raise ValueError(
                f"Unsupported channel count {v}. Supported channel count is {AUDIO_CHANNELS} (mono)."
            )
        return v

    @field_validator("encoding")
    @classmethod
    def validate_encoding(cls, v: str) -> str:
        if v.lower() != AUDIO_ENCODING:
            raise ValueError(
                f"Unsupported encoding '{v}'. Supported encoding is '{AUDIO_ENCODING}'."
            )
        return v.lower()

    @field_validator("frame_duration_ms")
    @classmethod
    def validate_frame_duration(cls, v: int) -> int:
        if v != AUDIO_FRAME_DURATION_MS:
            raise ValueError(
                f"Unsupported frame duration {v} ms. Supported frame duration is {AUDIO_FRAME_DURATION_MS} ms."
            )
        return v


class SessionReadyMessage(BaseModel):
    """Server handshake acknowledgement signaling readiness to accept binary audio frames."""

    type: Literal[MSG_SESSION_READY] = MSG_SESSION_READY
    protocol_version: str = AUDIO_PROTOCOL_VERSION
    session_id: str
    sample_rate: int = AUDIO_SAMPLE_RATE
    channels: int = AUDIO_CHANNELS
    encoding: str = AUDIO_ENCODING
    frame_duration_ms: int = AUDIO_FRAME_DURATION_MS
    samples_per_frame: int = AUDIO_SAMPLES_PER_FRAME
    payload_bytes_per_frame: int = AUDIO_PAYLOAD_BYTES
    header_bytes: int = AUDIO_HEADER_BYTES
    total_frame_bytes: int = AUDIO_TOTAL_FRAME_BYTES
    vad_enabled: bool = True
    vad_aggressiveness: int = 1


class SessionStopMessage(BaseModel):
    """Client message requesting graceful termination of the audio streaming session."""

    model_config = ConfigDict(extra="ignore")

    type: Literal[MSG_SESSION_STOP] = MSG_SESSION_STOP
    session_id: Optional[str] = None


class SessionStoppedMessage(BaseModel):
    """Server confirmation that the audio session has stopped with transport summary statistics."""

    type: Literal[MSG_SESSION_STOPPED] = MSG_SESSION_STOPPED
    session_id: str
    total_frames_received: int
    total_bytes_received: int
    total_duration_ms: int


class AudioAckMessage(BaseModel):
    """Periodic server acknowledgement of received audio frames with transport telemetry."""

    type: Literal[MSG_ACK] = MSG_ACK
    session_id: str
    sequence_number: int
    frames_received: int
    total_bytes_received: int
    duration_ms: int
    timestamp: datetime.datetime = Field(
        default_factory=lambda: datetime.datetime.now(datetime.timezone.utc)
    )


class SpeechStartedMessage(BaseModel):
    """Server VAD notification emitted when speech onset is confirmed."""

    type: Literal[MSG_SPEECH_STARTED] = MSG_SPEECH_STARTED
    session_id: str
    sequence_number: int
    event_index: int
    timestamp: datetime.datetime = Field(
        default_factory=lambda: datetime.datetime.now(datetime.timezone.utc)
    )


class SpeechEndedMessage(BaseModel):
    """Server VAD notification emitted when speech ends after hangover silence or session stop."""

    type: Literal[MSG_SPEECH_ENDED] = MSG_SPEECH_ENDED
    session_id: str
    sequence_number: int
    event_index: int
    speech_duration_ms: int
    total_speech_duration_ms: int
    speech_segments_count: int
    timestamp: datetime.datetime = Field(
        default_factory=lambda: datetime.datetime.now(datetime.timezone.utc)
    )


class AudioErrorMessage(BaseModel):
    """Server error notification sent before or upon protocol violation."""

    type: Literal[MSG_ERROR] = MSG_ERROR
    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None
