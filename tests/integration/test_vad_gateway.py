"""Integration tests for WebRTC VAD lifecycle over WS /ws/audio."""

import json
import uuid
import pytest
import pytest_asyncio
from sqlalchemy import select
from starlette.testclient import TestClient

from nudisetu.audio.constants import AUDIO_PAYLOAD_BYTES, AUDIO_PROTOCOL_VERSION
from nudisetu.audio.frame import pack_audio_frame
from nudisetu.audio.vad import VoiceActivityDetector
from nudisetu.main import app
from nudisetu.storage.database import check_database_health, close_engine, get_sessionmaker
from nudisetu.storage.models.session import SessionEvent, VoiceSession


@pytest_asyncio.fixture(scope="module", loop_scope="module", autouse=True)
async def vad_gateway_lifecycle():
    """Module-scoped database lifecycle fixture ensuring clean AsyncEngine disposal."""
    await close_engine()
    try:
        yield
    finally:
        await close_engine()


@pytest.fixture
def client():
    """TestClient fixture with FastAPI lifespan management."""
    with TestClient(app) as test_client:
        yield test_client


def _handshake(session_id: str) -> dict:
    return {
        "type": "session_start",
        "protocol_version": AUDIO_PROTOCOL_VERSION,
        "session_id": session_id,
        "sample_rate": 16000,
        "channels": 1,
        "encoding": "pcm_s16le",
        "frame_duration_ms": 20,
    }


class TestVadWebSocketIntegration:
    """Integration tests for real-time VAD transitions over WS /ws/audio."""

    def test_silence_session_emits_no_vad_events(self, client):
        """A session streaming silence receives session_ready + acks + session_stopped, zero speech events."""
        session_id = f"vad-silence-{uuid.uuid4()}"
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_handshake(session_id)))
            ready = json.loads(ws.receive_text())
            assert ready["type"] == "session_ready"
            assert ready["vad_enabled"] is True
            assert ready["vad_aggressiveness"] == 1

            silence_pcm = b"\x00\x00" * 320
            received_types = []
            for seq in range(25):
                ws.send_bytes(pack_audio_frame(seq, silence_pcm))
                if seq in (0, 24):
                    msg = json.loads(ws.receive_text())
                    received_types.append(msg["type"])

            ws.send_text(json.dumps({"type": "session_stop"}))
            stopped = json.loads(ws.receive_text())
            assert stopped["type"] == "session_stopped"
            assert stopped["total_frames_received"] == 25
            assert "speech_started" not in received_types
            assert "speech_ended" not in received_types

    def test_multiple_utterances_and_graceful_stop_vad_events(self, client, monkeypatch):
        """Verify speech_started and speech_ended events across two utterances without audio persistence."""
        # Inject deterministic frame-level speech decisions into webrtcvad.Vad for reproducible E2E WS test
        utterance_pattern = (
            [False] * 2
            + [True] * 5
            + [False] * 15  # Utterance 1 ends
            + [True] * 4    # Utterance 2 active at stop
        )

        class _DeterministicVad:
            def __init__(self, _aggressiveness: int):
                self._iter = iter(utterance_pattern)

            def is_speech(self, _pcm: bytes, _rate: int) -> bool:
                return next(self._iter, False)

        monkeypatch.setattr("nudisetu.audio.vad.webrtcvad.Vad", _DeterministicVad)

        session_id = str(uuid.uuid4())
        events = []
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_handshake(session_id)))
            ready = json.loads(ws.receive_text())
            assert ready["type"] == "session_ready"

            pcm = b"\x00" * AUDIO_PAYLOAD_BYTES
            for seq in range(len(utterance_pattern)):
                ws.send_bytes(pack_audio_frame(seq, pcm))

            ws.send_text(json.dumps({"type": "session_stop"}))
            while True:
                msg = json.loads(ws.receive_text())
                events.append(msg)
                if msg["type"] == "session_stopped":
                    break

        vad_events = [e for e in events if e["type"] in ("speech_started", "speech_ended")]
        assert [e["type"] for e in vad_events] == [
            "speech_started",
            "speech_ended",
            "speech_started",
            "speech_ended",
        ]
        assert vad_events[1]["speech_segments_count"] == 1
        assert vad_events[3]["speech_segments_count"] == 2
        assert vad_events[3]["total_speech_duration_ms"] > 0

        # Ensure zero audio payloads appear in any WebSocket event
        serialized = json.dumps(events)
        assert "pcm_data" not in serialized
        assert "raw_audio" not in serialized

    def test_unexpected_disconnect_during_active_speech_cleans_up(self, client, monkeypatch):
        """Unexpected disconnect mid-speech finalizes cleanly and keeps subsequent sessions healthy."""

        class _AlwaysSpeechVad:
            def __init__(self, _aggressiveness: int):
                pass

            def is_speech(self, _pcm: bytes, _rate: int) -> bool:
                return True

        monkeypatch.setattr("nudisetu.audio.vad.webrtcvad.Vad", _AlwaysSpeechVad)

        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_handshake(f"vad-abort-{uuid.uuid4()}")))
            ready = json.loads(ws.receive_text())
            assert ready["type"] == "session_ready"

            pcm = b"\x00" * AUDIO_PAYLOAD_BYTES
            for seq in range(5):
                ws.send_bytes(pack_audio_frame(seq, pcm))

            msgs = [json.loads(ws.receive_text()), json.loads(ws.receive_text())]
            assert any(m["type"] == "speech_started" for m in msgs)

        # New session starts cleanly after abrupt disconnect
        with client.websocket_connect("/ws/audio") as ws2:
            ws2.send_text(json.dumps(_handshake(f"vad-after-{uuid.uuid4()}")))
            ready2 = json.loads(ws2.receive_text())
            assert ready2["type"] == "session_ready"

    @pytest.mark.asyncio(loop_scope="module")
    async def test_vad_metadata_persisted_without_raw_audio_or_transcripts(self):
        """Verify DB persistence logs only integer VAD counts and zero raw audio or transcripts."""
        from nudisetu.audio.service import record_audio_session_start, record_audio_session_stop

        is_ready = await check_database_health()
        if not is_ready:
            pytest.skip("PostgreSQL unavailable")

        await close_engine()
        session_uuid = uuid.uuid4()

        await record_audio_session_start(session_id=str(session_uuid))
        await record_audio_session_stop(
            session_id=str(session_uuid),
            total_frames=50,
            total_duration_seconds=1,
            terminal_state="completed",
            speech_segments_count=2,
            total_speech_duration_ms=420,
        )

        session_factory = get_sessionmaker()
        async with session_factory() as db_session:
            stmt = select(VoiceSession).where(VoiceSession.session_token == str(session_uuid))
            voice_session = (await db_session.execute(stmt)).scalar_one_or_none()
            assert voice_session is not None

            ev_stmt = select(SessionEvent).where(SessionEvent.session_id == voice_session.id)
            events = (await db_session.execute(ev_stmt)).scalars().all()
            stop_events = [e for e in events if e.event_type == "AUDIO_SESSION_STOPPED"]
            assert len(stop_events) == 1
            payload = stop_events[0].structured_payload
            assert payload["speech_segments_count"] == 2
            assert payload["total_speech_duration_ms"] == 420
            payload_str = json.dumps(payload)
            assert "pcm_data" not in payload_str
            assert "transcript" not in payload_str
