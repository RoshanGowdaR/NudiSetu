"""Integration tests for the WebSocket streaming audio gateway (/ws/audio)."""

import json
import struct
import uuid
import pytest
import pytest_asyncio
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from nudisetu.audio.constants import (
    AUDIO_HEADER_FORMAT,
    AUDIO_PAYLOAD_BYTES,
    AUDIO_PROTOCOL_VERSION,
    AUDIO_TOTAL_FRAME_BYTES,
    ERR_AUDIO_BEFORE_HANDSHAKE,
    ERR_INCORRECT_PAYLOAD_LENGTH,
    ERR_INCORRECT_SAMPLE_COUNT,
    ERR_INVALID_CONTROL_MESSAGE,
    ERR_INVALID_FRAME_HEADER,
    ERR_INVALID_HANDSHAKE,
    ERR_OVERSIZED_FRAME,
    ERR_SESSION_TIMEOUT,
    ERR_UNEXPECTED_SEQUENCE,
    ERR_UNSUPPORTED_CHANNELS,
    ERR_UNSUPPORTED_ENCODING,
    ERR_UNSUPPORTED_SAMPLE_RATE,
    ERR_UNSUPPORTED_VERSION,
    WS_CLOSE_NORMAL,
    WS_CLOSE_POLICY_VIOLATION,
)
from nudisetu.audio.frame import pack_audio_frame
from nudisetu.audio.service import (
    record_audio_session_start,
    record_audio_session_stop,
)
from nudisetu.config import Settings, get_settings
from nudisetu.main import app
from nudisetu.storage.database import close_engine, get_sessionmaker
from nudisetu.storage.models.session import SessionEvent, VoiceSession


@pytest_asyncio.fixture(scope="module", loop_scope="module", autouse=True)
async def audio_gateway_lifecycle():
    """Module-scoped database lifecycle fixture ensuring clean AsyncEngine disposal."""
    await close_engine()
    try:
        yield
    finally:
        await close_engine()


@pytest.fixture
def client():
    """TestClient fixture for FastAPI application ensuring lifespan cleanup."""
    with TestClient(app) as test_client:
        yield test_client


def _valid_handshake(session_id: str = "test-session-uuid-1234") -> dict:
    """Helper returning a canonical valid session_start dictionary."""
    return {
        "type": "session_start",
        "protocol_version": AUDIO_PROTOCOL_VERSION,
        "session_id": session_id,
        "sample_rate": 16000,
        "channels": 1,
        "encoding": "pcm_s16le",
        "frame_duration_ms": 20,
    }


class TestAudioGatewayHandshake:
    """Handshake validation tests for /ws/audio."""

    def test_valid_handshake(self, client):
        """Valid handshake receives session_ready with canonical parameters."""
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_valid_handshake("session-valid-01")))
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "session_ready"
            assert resp["protocol_version"] == AUDIO_PROTOCOL_VERSION
            assert resp["session_id"] == "session-valid-01"
            assert resp["sample_rate"] == 16000
            assert resp["channels"] == 1
            assert resp["encoding"] == "pcm_s16le"
            assert resp["frame_duration_ms"] == 20
            assert resp["total_frame_bytes"] == AUDIO_TOTAL_FRAME_BYTES

    def test_valid_handshake_generates_uuid_when_omitted(self, client):
        """Server generates a valid UUID4 when session_id is omitted."""
        handshake = _valid_handshake()
        handshake.pop("session_id")
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(handshake))
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "session_ready"
            parsed = uuid.UUID(resp["session_id"])
            assert parsed.version == 4

    def test_invalid_protocol_version(self, client):
        """Unsupported protocol version must be rejected."""
        handshake = _valid_handshake()
        handshake["protocol_version"] = "9.9.9"
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(handshake))
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "error"
            assert resp["error_code"] == ERR_INVALID_HANDSHAKE
            assert ERR_UNSUPPORTED_VERSION in resp["details"]["error_codes"]

    def test_invalid_sample_rate(self, client):
        """Non-16000 Hz sample rate must be rejected."""
        handshake = _valid_handshake()
        handshake["sample_rate"] = 44100
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(handshake))
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "error"
            assert resp["error_code"] == ERR_INVALID_HANDSHAKE
            assert ERR_UNSUPPORTED_SAMPLE_RATE in resp["details"]["error_codes"]

    def test_invalid_channel_count(self, client):
        """Stereo or multi-channel must be rejected."""
        handshake = _valid_handshake()
        handshake["channels"] = 2
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(handshake))
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "error"
            assert resp["error_code"] == ERR_INVALID_HANDSHAKE
            assert ERR_UNSUPPORTED_CHANNELS in resp["details"]["error_codes"]

    def test_unsupported_encoding(self, client):
        """Unsupported encoding (e.g. mp3, aac, opus) must be rejected."""
        handshake = _valid_handshake()
        handshake["encoding"] = "opus"
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(handshake))
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "error"
            assert resp["error_code"] == ERR_INVALID_HANDSHAKE
            assert ERR_UNSUPPORTED_ENCODING in resp["details"]["error_codes"]

    def test_audio_before_handshake_rejected(self, client):
        """Sending binary audio bytes before completing handshake must be rejected."""
        dummy_frame = pack_audio_frame(0, b"\x00\x00" * 320)
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_bytes(dummy_frame)
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "error"
            assert resp["error_code"] == ERR_AUDIO_BEFORE_HANDSHAKE


class TestAudioGatewayStreamingAndValidation:
    """Frame transmission, sequencing, and boundary validation tests."""

    def test_valid_binary_frame_and_acknowledgement(self, client):
        """Valid binary frames trigger acknowledgements and transport metrics."""
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_valid_handshake("session-streaming-01")))
            ready = json.loads(ws.receive_text())
            assert ready["type"] == "session_ready"

            # Send Frame 0
            pcm = b"\x00\x00" * 320
            ws.send_bytes(pack_audio_frame(0, pcm))

            # Frame 0 must trigger an immediate ack
            ack = json.loads(ws.receive_text())
            assert ack["type"] == "ack"
            assert ack["sequence_number"] == 0
            assert ack["frames_received"] == 1
            assert ack["duration_ms"] == 20
            assert ack["total_bytes_received"] == AUDIO_TOTAL_FRAME_BYTES

    def test_reject_out_of_order_sequence(self, client):
        """Sending out-of-order sequence number must terminate with protocol error."""
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_valid_handshake("session-seq-err")))
            _ = ws.receive_text()

            pcm = b"\x00\x00" * 320
            # Send sequence 0 (valid)
            ws.send_bytes(pack_audio_frame(0, pcm))
            _ = ws.receive_text()  # Ack for frame 0

            # Send sequence 5 (skipping 1, 2, 3, 4)
            ws.send_bytes(pack_audio_frame(5, pcm))
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "error"
            assert resp["error_code"] == ERR_UNEXPECTED_SEQUENCE

    def test_reject_incorrect_payload_length(self, client):
        """Sending corrupted payload size must be rejected."""
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_valid_handshake("session-len-err")))
            _ = ws.receive_text()

            # 8-byte header + 300 bytes (invalid size)
            header = struct.pack(AUDIO_HEADER_FORMAT, 0, 320)
            ws.send_bytes(header + (b"\x00" * 300))
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "error"
            assert resp["error_code"] == ERR_INCORRECT_PAYLOAD_LENGTH

    def test_reject_oversized_audio_message(self, client):
        """Sending message larger than MAX_AUDIO_FRAME_SIZE_BYTES must be rejected."""
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_valid_handshake("session-oversize")))
            _ = ws.receive_text()

            # 2048 bytes (> 1024 max frame limit)
            ws.send_bytes(b"\x00" * 2048)
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "error"
            assert resp["error_code"] == ERR_OVERSIZED_FRAME

    def test_reject_short_and_empty_frame_header(self, client):
        """Empty or <8-byte binary frame must be rejected with INVALID_FRAME_HEADER."""
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_valid_handshake("session-hdr-err")))
            _ = ws.receive_text()

            ws.send_bytes(b"\x00\x01\x02")
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "error"
            assert resp["error_code"] == ERR_INVALID_FRAME_HEADER

    def test_reject_incorrect_sample_count(self, client):
        """Frame with sample_count != 320 must be rejected with INCORRECT_SAMPLE_COUNT."""
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_valid_handshake("session-sc-err")))
            _ = ws.receive_text()

            header = struct.pack(AUDIO_HEADER_FORMAT, 0, 160)
            ws.send_bytes(header + (b"\x00" * AUDIO_PAYLOAD_BYTES))
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "error"
            assert resp["error_code"] == ERR_INCORRECT_SAMPLE_COUNT

    def test_reject_invalid_control_message_during_stream(self, client):
        """Malformed or unknown text control messages must receive an explicit error."""
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_valid_handshake("session-ctrl-err")))
            _ = ws.receive_text()

            ws.send_text(json.dumps({"type": "unknown_command"}))
            resp = json.loads(ws.receive_text())
            assert resp["type"] == "error"
            assert resp["error_code"] == ERR_INVALID_CONTROL_MESSAGE


class TestAudioGatewayLifecycleAndCleanup:
    """Lifecycle stop, disconnect, and privacy compliance tests."""

    def test_graceful_stop_message_handling(self, client):
        """Client sending session_stop receives session_stopped summary and closes normally."""
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_valid_handshake("session-stop-test")))
            _ = ws.receive_text()

            pcm = b"\x00\x00" * 320
            # Send 3 frames (0, 1, 2)
            for seq in range(3):
                ws.send_bytes(pack_audio_frame(seq, pcm))
                if seq == 0:
                    _ = ws.receive_text()  # Ack 0

            # Send session_stop
            ws.send_text(json.dumps({"type": "session_stop"}))
            summary = json.loads(ws.receive_text())
            assert summary["type"] == "session_stopped"
            assert summary["total_frames_received"] == 3
            assert summary["total_duration_ms"] == 60  # 3 * 20 ms
            assert summary["total_bytes_received"] == 3 * AUDIO_TOTAL_FRAME_BYTES

    def test_unauthorized_origin_rejected(self, client):
        """Connections with unauthorized, empty, or null Origin headers must be rejected."""
        for unauthorized_origin in ("http://evil-attacker.example.com", "", "null"):
            with pytest.raises(WebSocketDisconnect) as exc_info:
                with client.websocket_connect(
                    "/ws/audio",
                    headers={"Origin": unauthorized_origin},
                ) as ws:
                    pass
            assert exc_info.value.code == WS_CLOSE_POLICY_VIOLATION

    def test_unexpected_disconnect_cleanup(self, client):
        """Unexpected client disconnect after handshake cleans up cleanly without crashing."""
        with client.websocket_connect("/ws/audio") as ws:
            ws.send_text(json.dumps(_valid_handshake(f"abort-{uuid.uuid4()}")))
            ready = json.loads(ws.receive_text())
            assert ready["type"] == "session_ready"
            ws.send_bytes(pack_audio_frame(0, b"\x00\x00" * 320))
            ack = json.loads(ws.receive_text())
            assert ack["type"] == "ack"
        # Exiting context closes WebSocket abruptly without session_stop; subsequent connections remain healthy
        with client.websocket_connect("/ws/audio") as ws2:
            ws2.send_text(json.dumps(_valid_handshake(f"after-{uuid.uuid4()}")))
            ready2 = json.loads(ws2.receive_text())
            assert ready2["type"] == "session_ready"

    def test_max_session_duration_timeout_enforced(self, client):
        """Session exceeding configured max_audio_session_duration_seconds times out cleanly."""
        custom_settings = Settings(max_audio_session_duration_seconds=1)
        app.dependency_overrides[get_settings] = lambda: custom_settings
        try:
            with client.websocket_connect("/ws/audio") as ws:
                ws.send_text(json.dumps(_valid_handshake(f"timeout-{uuid.uuid4()}")))
                ready = json.loads(ws.receive_text())
                assert ready["type"] == "session_ready"
                resp = json.loads(ws.receive_text())
                assert resp["type"] == "error"
                assert resp["error_code"] == ERR_SESSION_TIMEOUT
        finally:
            app.dependency_overrides.clear()

    def test_authorized_origin_accepted(self, client):
        """Connections from authorized development origins must be accepted."""
        allowed_origin = "http://localhost:5173"
        with client.websocket_connect(
            "/ws/audio",
            headers={"Origin": allowed_origin},
        ) as ws:
            ws.send_text(json.dumps(_valid_handshake("session-allowed-origin")))
            ready = json.loads(ws.receive_text())
            assert ready["type"] == "session_ready"

    @pytest.mark.asyncio(loop_scope="module")
    async def test_no_raw_audio_persistence_in_database(self):
        """Verify that session metadata is logged in PostgreSQL, but ZERO raw audio is stored."""
        from sqlalchemy import select

        # Reset engine to guarantee clean asyncpg loop association
        await close_engine()

        test_session_id = f"test-sess-{uuid.uuid4()}"
        session_uuid = uuid.UUID(test_session_id[10:])

        # Test service layer recording
        await record_audio_session_start(
            session_id=str(session_uuid),
            channel="browser_simulator",
            protocol_version="1.0.0",
        )
        await record_audio_session_stop(
            session_id=str(session_uuid),
            total_frames=10,
            total_duration_seconds=1,
            terminal_state="completed",
        )

        # Inspect database records
        session_factory = get_sessionmaker()
        async with session_factory() as db_session:
            stmt = select(VoiceSession).where(VoiceSession.session_token == str(session_uuid))
            res = await db_session.execute(stmt)
            voice_session = res.scalar_one_or_none()

            assert voice_session is not None
            assert voice_session.channel == "browser_simulator"
            assert voice_session.terminal_state == "completed"
            assert voice_session.total_duration_seconds == 1

            # Check all session events
            event_stmt = select(SessionEvent).where(SessionEvent.session_id == voice_session.id)
            event_res = await db_session.execute(event_stmt)
            events = event_res.scalars().all()
            assert len(events) >= 2

            for event in events:
                payload_str = json.dumps(event.structured_payload)
                # Assert no raw PCM or audio hex is logged
                assert "pcm_data" not in payload_str
                assert "raw_audio" not in payload_str
                assert event.pii_redaction_verified is True
