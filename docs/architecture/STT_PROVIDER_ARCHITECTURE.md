# NudiSetu Local STT Provider Architecture (Day 7)

**Document Version:** 1.0.0  
**Effective Date:** 2026-12-22  
**Status:** Design & Interface Baseline (`stt_enabled = False` by default)  
**Core Architectural Axiom:** **"CODE DECIDES. LLM SPEAKS."**

---

## 1. End-to-End Pipeline & Responsibility Separation

```mermaid
flowchart LR
    Mic["Browser Microphone"] --> AW["AudioWorkletProcessor<br/>(16 kHz mono S16LE, 20 ms)"]
    AW --> WS["FastAPI WS /ws/audio<br/>(Existing Day 5 Protocol)"]
    WS --> VAD["WebRTC VAD<br/>(Existing Day 6 State Machine)"]
    VAD -->|"speech_ended (in-memory segment)"| Runner["AsyncSTTRunner<br/>(Feature Flag: stt_enabled=False)"]
    Runner -->|"asyncio.to_thread + timeout"| Provider["STTProvider ABC<br/>(Interchangeable Local Backend)"]
    Provider -->|"Ephemeral TranscriptionResult"| UI["Temporary UI Display<br/>(Not enabled in Day 7)"]
    WS -->|"Minimal Metadata Only<br/>(Zero Audio, Zero Transcripts)"| DB[("PostgreSQL 16")]
```

### Strict Ownership Boundaries
| Layer | Responsibility | Forbidden Actions |
| :--- | :--- | :--- |
| **Audio / VAD (`nudisetu.audio`)** | Canonical 16 kHz PCM framing, WebSocket lifecycle, `SILENCE -> SPEECH -> SILENCE` transitions | Storing raw PCM on disk/DB; running blocking ML inference on event loop |
| **STT Layer (`nudisetu.stt`)** | Ephemeral speech-to-text conversion (`pcm_audio -> TranscriptionResult`), Unicode normalization, evaluation metrics | Controlling loan flow, writing transcripts to PostgreSQL/logs, issuing credit decisions |
| **Policy Layer (`nudisetu.policy`)** | Deterministic loan questionnaire, state transitions, FOIR/LTV arithmetic, consent, escalation | Depending on raw unverified STT strings directly for eligibility decisions |

---

## 2. Implemented Interfaces (`src/nudisetu/stt/`)

1. **`STTProvider` (`provider.py`):**
   - `name: str` — stable backend identifier.
   - `is_available() -> bool` — checks local runtime and weights without network access.
   - `transcribe_sync(pcm_audio: bytes, sample_rate: int = 16000, language_hint: Optional[str] = None) -> TranscriptionResult` — executes local CPU/GPU inference purely in memory.
2. **`DisabledSTTProvider` (`provider.py`):**
   - Default implementation whenever `Settings.stt_enabled` is `False` or `Settings.stt_provider == "disabled"`.
   - Raises `STTUnavailableError` immediately without touching disk, network, or models.
3. **`AsyncSTTRunner` (`provider.py`):**
   - Enforces `enabled` flag and `is_available()` check before invocation.
   - Runs `validate_pcm_input()` (`16,000 Hz`, non-empty, even S16LE byte count, `<= max_duration_seconds`).
   - Offloads blocking inference via `asyncio.to_thread(...)` wrapped in `asyncio.wait_for(..., timeout=stt_timeout_seconds)` so the FastAPI event loop stays responsive.
   - Maps timeouts to `STTTimeoutError` and unexpected runtime faults to `STTError` without leaking internal exception messages.
   - Logs **only** operational metadata (`provider`, `audio_ms`, `latency_ms`, `chars`, `experimental`). **Never logs `result.text` or `pcm_bytes`.**
4. **Configuration Flags (`src/nudisetu/config.py`):**
   - `stt_enabled: bool = False`
   - `stt_provider: str = "disabled"`
   - `stt_timeout_seconds: float = 15.0`
   - `stt_max_utterance_seconds: float = 30.0`

---

## 3. Why Live WebSocket STT Integration Is Deferred (Day 7 Gate)

Per Day 7 acceptance rules:
- Live WebSocket `transcription_result` streaming and frontend transcript display are **not enabled** in Day 7 because:
  1. The **Indian English (`en-IN`)** benchmark category has `0` authorized human-verified clips (`ai4bharat/Svarah` is gated; untagged mirrors were rejected).
  2. Candidate **Hima-ASR** carries **Gemma Terms of Use** (`Section 3.2 Prohibited Use Policy`), requiring legal review before commercial/financial deployment.
  3. Day 7 delivers the **repeatable evaluation framework, normalization/metrics engine, provider abstraction, isolated benchmarks, and security invariants** without regressing Day 5/6 or exposing unverified transcripts in the UI.
- When Day 8+ enables an approved provider, it will attach **strictly behind `stt_enabled=True`**, clear temporary transcript state at session stop, label output as experimental, and never auto-submit loan fields from STT output without deterministic confirmation.

---

## 4. Privacy & Security Invariants

- **Zero Disk Audio:** `STTProvider` accepts raw `bytes` in memory; temporary customer WAV files are prohibited.
- **Zero Transcript Persistence:** No transcripts are written to `voice_sessions`, `session_events`, `audit_events`, or application logs.
- **Zero Cloud Egress:** All benchmarked providers execute locally (`HF_HUB_OFFLINE=1`, `CACTUS_TELEMETRY=0`).
- **Process Isolation:** Experimental model runtimes (`cactus-compute`, `onnxruntime`, `faster-whisper`) remain outside `.venv` in isolated benchmark environments until a single production backend is approved.
- **Dataset Grouping & Provenance:** Acquisition scripts (`scripts/data/fetch_indic_diarbench.py`) preserve `raw_reference_text`, `recording_id`, `source_url`, `dataset_revision`, `license`, and `human_audio_verified=False` so unreviewed heuristic crops and distinct datasets (Indic DiarBench vs Svarah vs Common Voice) are never silently pooled into one score.
