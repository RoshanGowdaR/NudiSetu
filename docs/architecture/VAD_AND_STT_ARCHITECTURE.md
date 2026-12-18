# VAD and Local STT Architecture: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-12-17  
**Status:** Day 6 VAD Active / Local STT Feasibility Baseline  

---

## 1. End-to-End Day 6 Pipeline Architecture

```mermaid
flowchart LR
    Mic["Browser Mic (44.1/48 kHz)"] --> AW["AudioWorkletProcessor<br/>(Mono + Blackman-Sinc 16 kHz + S16LE + 320-sample)"]
    AW --> BP["BackpressureFrameTransmitter<br/>(Bounded Queue + Contiguous Seq)"]
    BP -->|"648 B Binary Frame (8 B BE Header + 640 B PCM)"| WS["FastAPI WS /ws/audio"]
    WS --> Parse["parse_audio_frame &<br/>AudioSessionState"]
    Parse -->|"640 B PCM S16LE (No Header)"| VAD["VoiceActivityDetector<br/>(webrtcvad Mode 1 + Rolling Window + 300ms Hangover)"]
    VAD -->|"speech_started / speech_ended JSON"| UI["NudiSetu Voice Simulator UI"]
    Parse -->|"Periodic ack / session_stopped"| UI
    Parse -->|"Minimal Metadata Only (No Audio/Transcript)"| DB[("PostgreSQL 16<br/>voice_sessions & session_events")]
```

---

## 2. Boundary Contracts

1. **Canonical Audio Contract (Unchanged from Day 5):** `16,000 Hz`, `1` channel (mono), `pcm_s16le`, `20 ms` frames (`320` samples = `640` PCM bytes + `8`-byte big-endian `!II` header = `648` wire bytes).
2. **VAD Isolation Rule:** `VoiceActivityDetector` consumes only validated `640`-byte PCM payloads from `AudioSessionState`, never opens audio hardware, and never persists PCM frames.
3. **Bounded Pre-Roll Design:** Up to `vad_pre_roll_frames` (`5` frames = `100 ms` = `3,200` bytes) are retained in a bounded ring `deque` during `SILENCE` to support future Day 7 STT segment boundary handoff without clipping word onsets, and are purged immediately on `speech_ended`, `stop`, or error.
4. **Protocol Separation of Concerns:**
   - **Transport Layer:** `ack`, `session_stopped` (tracks bytes & frame sequence integrity).
   - **Activity Layer:** `speech_started`, `speech_ended` (tracks speech presence & segment timing via WebRTC VAD).
   - **Transcription Layer (Day 7 Scope):** Not attached to live WebSocket sessions in Day 6; experimental STT models remain strictly isolated outside the FastAPI process.

---

## 3. Target Day 7 Local STT Integration Path

When Day 7 begins, `VoiceActivityDetector` transitions (`SILENCE -> SPEECH -> SILENCE`) will bound utterance audio segments in memory (`pre_roll + active_speech_frames`, capped by a maximum utterance duration) and dispatch completed segments to a dedicated, memory-gated local ASR worker (comparing `faster-whisper` INT8 / ONNX Kannada vs `shruti-kannada` on real local Kannada/Kanglish benchmarks) before passing normalized text into the deterministic conversation state machine (**CODE DECIDES. LLM SPEAKS.**).
