"""Constants for NudiSetu WebSocket audio transport protocol and format."""

# Protocol Version
AUDIO_PROTOCOL_VERSION: str = "1.0.0"

# Audio Format Specification (Canonical)
AUDIO_ENCODING: str = "pcm_s16le"
AUDIO_SAMPLE_RATE: int = 16000          # 16 kHz
AUDIO_CHANNELS: int = 1                 # Mono
AUDIO_FRAME_DURATION_MS: int = 20       # 20 milliseconds
AUDIO_SAMPLES_PER_FRAME: int = 320      # 16000 * 0.02 = 320 samples
AUDIO_BYTES_PER_SAMPLE: int = 2         # 16-bit = 2 bytes
AUDIO_PAYLOAD_BYTES: int = 640          # 320 samples * 2 bytes = 640 bytes

# Binary Frame Structure
# Header: 8 bytes big-endian [4 bytes uint32 sequence_number, 4 bytes uint32 sample_count]
AUDIO_HEADER_BYTES: int = 8
AUDIO_TOTAL_FRAME_BYTES: int = 648      # 8 + 640 = 648 bytes
AUDIO_HEADER_FORMAT: str = "!II"        # Big-endian: uint32 sequence, uint32 sample_count

# Resource and Buffer Limits
MAX_AUDIO_FRAME_SIZE_BYTES: int = 1024  # Max allowed binary message size
MAX_CONTROL_MESSAGE_BYTES: int = 4096   # Max allowed JSON control message size
MAX_SESSION_DURATION_SECONDS: int = 1800 # 30 minutes simulator safety limit
MAX_FRAME_BUFFER_CAPACITY: int = 100    # Bounded in-memory frame buffer (~2 seconds)
DEFAULT_ACK_INTERVAL_FRAMES: int = 25   # Send ack every 25 frames (500 ms)

# Control Message Types
MSG_SESSION_START: str = "session_start"
MSG_SESSION_READY: str = "session_ready"
MSG_SESSION_STOP: str = "session_stop"
MSG_SESSION_STOPPED: str = "session_stopped"
MSG_ACK: str = "ack"
MSG_SPEECH_STARTED: str = "speech_started"
MSG_SPEECH_ENDED: str = "speech_ended"
MSG_ERROR: str = "error"

# Voice Activity Detection Defaults & States
VAD_STATE_SILENCE: str = "silence"
VAD_STATE_SPEECH: str = "speech"
VAD_DEFAULT_AGGRESSIVENESS: int = 1
VAD_DEFAULT_START_WINDOW_FRAMES: int = 5
VAD_DEFAULT_START_THRESHOLD: int = 3
VAD_DEFAULT_END_SILENCE_FRAMES: int = 15
VAD_DEFAULT_PRE_ROLL_FRAMES: int = 5

# WebSocket Custom Close Codes
WS_CLOSE_NORMAL: int = 1000
WS_CLOSE_PROTOCOL_ERROR: int = 1002
WS_CLOSE_INVALID_PAYLOAD: int = 1007
WS_CLOSE_POLICY_VIOLATION: int = 1008
WS_CLOSE_INTERNAL_ERROR: int = 1011

# Error Codes
ERR_INVALID_HANDSHAKE: str = "INVALID_HANDSHAKE"
ERR_UNSUPPORTED_VERSION: str = "UNSUPPORTED_VERSION"
ERR_UNSUPPORTED_SAMPLE_RATE: str = "UNSUPPORTED_SAMPLE_RATE"
ERR_UNSUPPORTED_CHANNELS: str = "UNSUPPORTED_CHANNELS"
ERR_UNSUPPORTED_ENCODING: str = "UNSUPPORTED_ENCODING"
ERR_UNSUPPORTED_FRAME_DURATION: str = "UNSUPPORTED_FRAME_DURATION"
ERR_AUDIO_BEFORE_HANDSHAKE: str = "AUDIO_BEFORE_HANDSHAKE"
ERR_INVALID_FRAME_HEADER: str = "INVALID_FRAME_HEADER"
ERR_INCORRECT_PAYLOAD_LENGTH: str = "INCORRECT_PAYLOAD_LENGTH"
ERR_INCORRECT_SAMPLE_COUNT: str = "INCORRECT_SAMPLE_COUNT"
ERR_UNEXPECTED_SEQUENCE: str = "UNEXPECTED_SEQUENCE"
ERR_OVERSIZED_FRAME: str = "OVERSIZED_FRAME"
ERR_SESSION_TIMEOUT: str = "SESSION_TIMEOUT"
ERR_FORBIDDEN_ORIGIN: str = "FORBIDDEN_ORIGIN"
ERR_INVALID_CONTROL_MESSAGE: str = "INVALID_CONTROL_MESSAGE"
ERR_VAD_PROCESSING_ERROR: str = "VAD_PROCESSING_ERROR"
