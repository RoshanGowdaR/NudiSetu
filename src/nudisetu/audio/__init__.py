"""NudiSetu streaming audio gateway, VAD, and resampling service."""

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
)
from nudisetu.audio.frame import (
    AudioFrame,
    AudioFrameValidationError,
    pack_audio_frame,
    parse_audio_frame,
)
from nudisetu.audio.router import audio_router
from nudisetu.audio.schemas import (
    AudioAckMessage,
    AudioErrorMessage,
    SessionReadyMessage,
    SessionStartMessage,
    SessionStopMessage,
    SessionStoppedMessage,
    SpeechEndedMessage,
    SpeechStartedMessage,
)
from nudisetu.audio.session import AudioSessionState
from nudisetu.audio.vad import VoiceActivityDetector

__all__ = [
    "AUDIO_CHANNELS",
    "AUDIO_ENCODING",
    "AUDIO_FRAME_DURATION_MS",
    "AUDIO_HEADER_BYTES",
    "AUDIO_PAYLOAD_BYTES",
    "AUDIO_PROTOCOL_VERSION",
    "AUDIO_SAMPLES_PER_FRAME",
    "AUDIO_SAMPLE_RATE",
    "AUDIO_TOTAL_FRAME_BYTES",
    "AudioAckMessage",
    "AudioErrorMessage",
    "AudioFrame",
    "AudioFrameValidationError",
    "AudioSessionState",
    "SessionReadyMessage",
    "SessionStartMessage",
    "SessionStopMessage",
    "SessionStoppedMessage",
    "SpeechEndedMessage",
    "SpeechStartedMessage",
    "VoiceActivityDetector",
    "audio_router",
    "pack_audio_frame",
    "parse_audio_frame",
]
