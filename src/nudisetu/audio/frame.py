"""Binary audio frame packing, parsing, and validation."""

from dataclasses import dataclass
import struct
from typing import Optional

from nudisetu.audio.constants import (
    AUDIO_HEADER_BYTES,
    AUDIO_HEADER_FORMAT,
    AUDIO_PAYLOAD_BYTES,
    AUDIO_SAMPLES_PER_FRAME,
    AUDIO_TOTAL_FRAME_BYTES,
    ERR_INCORRECT_PAYLOAD_LENGTH,
    ERR_INCORRECT_SAMPLE_COUNT,
    ERR_INVALID_FRAME_HEADER,
    ERR_OVERSIZED_FRAME,
    MAX_AUDIO_FRAME_SIZE_BYTES,
)


class AudioFrameValidationError(Exception):
    """Raised when a binary audio frame violates format, header, or payload constraints."""

    def __init__(self, error_code: str, message: str):
        super().__init__(message)
        self.error_code = error_code
        self.message = message


@dataclass(frozen=True)
class AudioFrame:
    """Validated audio frame with sequence metadata and PCM S16LE payload."""

    sequence_number: int
    sample_count: int
    pcm_data: bytes

    @property
    def payload_bytes(self) -> int:
        return len(self.pcm_data)


def parse_audio_frame(
    data: bytes,
    max_frame_size_bytes: int = MAX_AUDIO_FRAME_SIZE_BYTES,
) -> AudioFrame:
    """Parse and validate a raw binary WebSocket message as a canonical audio frame.
    
    Frame Layout:
    - Bytes 0..3: sequence_number (uint32, big-endian)
    - Bytes 4..7: sample_count (uint32, big-endian)
    - Bytes 8..647: pcm_data (640 bytes, signed 16-bit little-endian PCM)
    
    Total Length: Exactly 648 bytes.
    """
    total_len = len(data)

    if total_len > max_frame_size_bytes:
        raise AudioFrameValidationError(
            ERR_OVERSIZED_FRAME,
            f"Audio frame length {total_len} bytes exceeds maximum allowed {max_frame_size_bytes} bytes.",
        )

    if total_len < AUDIO_HEADER_BYTES:
        raise AudioFrameValidationError(
            ERR_INVALID_FRAME_HEADER,
            f"Audio frame of {total_len} bytes is too short to contain the 8-byte header.",
        )

    if total_len != AUDIO_TOTAL_FRAME_BYTES:
        raise AudioFrameValidationError(
            ERR_INCORRECT_PAYLOAD_LENGTH,
            f"Audio frame length {total_len} bytes does not match canonical {AUDIO_TOTAL_FRAME_BYTES} bytes "
            f"({AUDIO_HEADER_BYTES} header + {AUDIO_PAYLOAD_BYTES} PCM payload).",
        )

    try:
        sequence_number, sample_count = struct.unpack(
            AUDIO_HEADER_FORMAT, data[:AUDIO_HEADER_BYTES]
        )
    except struct.error as e:
        raise AudioFrameValidationError(
            ERR_INVALID_FRAME_HEADER,
            f"Failed to unpack 8-byte frame header: {str(e)}",
        ) from e

    if sample_count != AUDIO_SAMPLES_PER_FRAME:
        raise AudioFrameValidationError(
            ERR_INCORRECT_SAMPLE_COUNT,
            f"Frame sample count {sample_count} does not match expected {AUDIO_SAMPLES_PER_FRAME} samples (20 ms at 16 kHz).",
        )

    pcm_data = data[AUDIO_HEADER_BYTES:]
    if len(pcm_data) != AUDIO_PAYLOAD_BYTES:
        raise AudioFrameValidationError(
            ERR_INCORRECT_PAYLOAD_LENGTH,
            f"PCM payload length {len(pcm_data)} bytes does not match expected {AUDIO_PAYLOAD_BYTES} bytes.",
        )

    return AudioFrame(
        sequence_number=sequence_number,
        sample_count=sample_count,
        pcm_data=pcm_data,
    )


def pack_audio_frame(
    sequence_number: int,
    pcm_data: bytes,
    sample_count: Optional[int] = None,
) -> bytes:
    """Pack an 8-byte big-endian header and PCM payload into a binary audio frame."""
    if sample_count is None:
        sample_count = len(pcm_data) // 2

    header = struct.pack(AUDIO_HEADER_FORMAT, sequence_number, sample_count)
    return header + pcm_data
