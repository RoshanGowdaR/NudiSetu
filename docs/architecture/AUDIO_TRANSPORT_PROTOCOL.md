# NudiSetu Audio Transport Protocol Specification (`v1.0.0`)

**Document Version:** 1.0.0  
**Effective Date:** 2026-12-17  
**Endpoint:** `WS /ws/audio` (localhost-only `127.0.0.1:8000`)  
**Status:** Implemented & Verified (Day 5 Baseline)

---

## 1. Purpose & Transport Overview

The NudiSetu Audio Transport Protocol defines a deterministic, low-latency, privacy-preserving WebSocket streaming contract between the browser-based **NudiSetu Voice Simulator** and the **FastAPI Audio Gateway**.

```
Browser Mic (44.1/48 kHz)
  └─▶ AudioWorkletProcessor (Mono Downmix + Blackman-Sinc Resample → 16 kHz + S16LE + 320-sample Framing)
        └─▶ BackpressureFrameTransmitter (Bounded Queue + Contiguous Sequence Assignment)
              └─▶ WebSocket Binary Frame (648 B = 8 B BE Header + 640 B PCM S16LE)
                    └─▶ FastAPI WS /ws/audio (Origin Check → Handshake → Frame Validation → Ack)
```

---

## 2. Canonical Audio Format

Every binary audio frame transmitted after session initialization MUST conform strictly to:

| Property | Required Value | Notes |
| :--- | :--- | :--- |
| **Encoding** | `pcm_s16le` | Signed 16-bit integer, little-endian |
| **Sample Rate** | `16000` Hz | 16 kHz canonical STT input rate |
| **Channels** | `1` | Mono |
| **Frame Duration** | `20` ms | Fixed packetization interval |
| **Samples per Frame** | `320` | `16000 * 0.020 = 320` |
| **Payload Bytes** | `640` | `320 * 2` bytes |
| **Header Bytes** | `8` | Big-endian sequence & sample count |
| **Total Binary Frame** | `648` bytes | Exact wire size per normal frame |

---

## 3. Binary Frame Layout

Each binary WebSocket message uses an 8-byte big-endian header (`!II` in `struct.unpack`) followed by 640 bytes of little-endian signed 16-bit PCM audio:

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                   sequence_number (uint32, BE)                |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                    sample_count = 320 (uint32, BE)            |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                                                               |
|             PCM S16LE Payload (640 bytes / 320 samples)       |
|                                                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```

- `sequence_number`: Contiguous 0-based monotonically increasing unsigned 32-bit integer (`0, 1, 2, ...`) assigned to frames actually transmitted.
- `sample_count`: Must be exactly `320`.
- `pcm_data`: Exactly `640` bytes (`320` signed 16-bit little-endian samples).

---

## 4. Control Message Schemas (JSON Text Frames)

All control frames are UTF-8 JSON text WebSocket messages capped at `4096` bytes (`max_audio_control_message_bytes`).

### 4.1 `session_start` (Client → Server)

Sent immediately upon WebSocket connection open, before any binary audio frame:

```json
{
  "type": "session_start",
  "protocol_version": "1.0.0",
  "session_id": "42f9d5a8-038d-4996-b323-814ebf094017",
  "sample_rate": 16000,
  "channels": 1,
  "encoding": "pcm_s16le",
  "frame_duration_ms": 20
}
```

- `session_id` is optional; if omitted or blank, the server generates a fresh UUIDv4. Maximum length is 64 characters.

### 4.2 `session_ready` (Server → Client)

Returned after strict handshake validation succeeds:

```json
{
  "type": "session_ready",
  "protocol_version": "1.0.0",
  "session_id": "42f9d5a8-038d-4996-b323-814ebf094017",
  "sample_rate": 16000,
  "channels": 1,
  "encoding": "pcm_s16le",
  "frame_duration_ms": 20,
  "samples_per_frame": 320,
  "payload_bytes_per_frame": 640,
  "header_bytes": 8,
  "total_frame_bytes": 648
}
```

### 4.3 `ack` (Server → Client)

Sent on the first frame (`frames_received == 1`) and every `audio_ack_interval_frames` (default `25` frames = `500` ms):

```json
{
  "type": "ack",
  "session_id": "42f9d5a8-038d-4996-b323-814ebf094017",
  "sequence_number": 24,
  "frames_received": 25,
  "total_bytes_received": 16200,
  "duration_ms": 500,
  "timestamp": "2026-12-17T17:00:00.000000Z"
}
```

### 4.4 `session_stop` (Client → Server)

Sent to terminate streaming gracefully:

```json
{
  "type": "session_stop",
  "session_id": "42f9d5a8-038d-4996-b323-814ebf094017"
}
```

### 4.5 `session_stopped` (Server → Client)

Server summary returned before closing with WebSocket code `1000`:

```json
{
  "type": "session_stopped",
  "session_id": "42f9d5a8-038d-4996-b323-814ebf094017",
  "total_frames_received": 1270,
  "total_bytes_received": 822960,
  "total_duration_ms": 25400
}
```

### 4.6 `error` (Server → Client)

Sent before closing on validation or protocol violations:

```json
{
  "type": "error",
  "error_code": "UNEXPECTED_SEQUENCE",
  "message": "Unexpected frame sequence number 5. Expected sequence number was 1.",
  "details": null
}
```

---

## 5. Validation Rules & Error Codes

The gateway performs zero silent repair; malformed inputs fail closed with an `error` message and explicit WebSocket close code:

| Error Code | Trigger Condition | Close Code |
| :--- | :--- | :--- |
| `FORBIDDEN_ORIGIN` | Cross-origin, empty, or `"null"` browser `Origin` header | `1008` |
| `AUDIO_BEFORE_HANDSHAKE` | Binary/empty payload received before `session_start` | `1002` |
| `INVALID_HANDSHAKE` | Malformed JSON or failed field validation (sub-codes in `details.error_codes`: `UNSUPPORTED_VERSION`, `UNSUPPORTED_SAMPLE_RATE`, `UNSUPPORTED_CHANNELS`, `UNSUPPORTED_ENCODING`, `UNSUPPORTED_FRAME_DURATION`) | `1002` / `1007` |
| `INVALID_CONTROL_MESSAGE` | Malformed JSON, unknown control `type`, or text frame > `4096` bytes | `1002` / `1007` |
| `OVERSIZED_FRAME` | Binary message > `1024` bytes (`max_audio_frame_size_bytes`) | `1007` |
| `INVALID_FRAME_HEADER` | Binary message < `8` bytes (including empty `b""`) | `1007` |
| `INCORRECT_PAYLOAD_LENGTH` | Binary message != `648` bytes (`8 + 640`) | `1007` |
| `INCORRECT_SAMPLE_COUNT` | Header `sample_count != 320` | `1007` |
| `UNEXPECTED_SEQUENCE` | Non-contiguous or non-zero initial sequence number | `1002` |
| `SESSION_TIMEOUT` | Session exceeds `max_audio_session_duration_seconds` (default `1800`s) | `1008` |

---

## 6. Resource Limits, Backpressure & Privacy Guarantees

- **Bounded Server Buffer:** `AudioSessionState.frame_buffer` uses `collections.deque(maxlen=audio_frame_buffer_capacity)` (default `100` frames ≈ `2` seconds) and is explicitly cleared on `stop()`.
- **Bounded Client Worklet Buffer:** `AudioCaptureProcessor` caps its Int16 sample queue at `3200` samples (`200` ms at 16 kHz) and drops overflow samples rather than growing memory.
- **Client Backpressure Protection:** `BackpressureFrameTransmitter` monitors `WebSocket.bufferedAmount` (threshold `16384` bytes) and caps pending frames (`25`). When congested, oldest frames are dropped *before* sequence assignment so transmitted frames remain strictly contiguous.
- **Zero Audio Persistence:** Neither PostgreSQL (`voice_sessions`, `session_events`) nor filesystem logs store PCM payloads, recordings, or transcripts.
