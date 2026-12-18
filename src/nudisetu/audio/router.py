"""FastAPI WebSocket audio streaming gateway endpoint and connection lifecycle."""

import asyncio
import json
import logging
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from nudisetu.audio.constants import (
    ERR_AUDIO_BEFORE_HANDSHAKE,
    ERR_INVALID_CONTROL_MESSAGE,
    ERR_INVALID_HANDSHAKE,
    ERR_OVERSIZED_FRAME,
    ERR_SESSION_TIMEOUT,
    ERR_UNSUPPORTED_CHANNELS,
    ERR_UNSUPPORTED_ENCODING,
    ERR_UNSUPPORTED_FRAME_DURATION,
    ERR_UNSUPPORTED_SAMPLE_RATE,
    ERR_UNSUPPORTED_VERSION,
    ERR_VAD_PROCESSING_ERROR,
    MSG_SESSION_STOP,
    WS_CLOSE_INTERNAL_ERROR,
    WS_CLOSE_INVALID_PAYLOAD,
    WS_CLOSE_NORMAL,
    WS_CLOSE_POLICY_VIOLATION,
    WS_CLOSE_PROTOCOL_ERROR,
)
from nudisetu.audio.frame import AudioFrameValidationError, parse_audio_frame
from nudisetu.audio.schemas import (
    AudioErrorMessage,
    SessionReadyMessage,
    SessionStartMessage,
    SessionStopMessage,
)
from nudisetu.audio.service import (
    record_audio_session_start,
    record_audio_session_stop,
)
from nudisetu.audio.session import AudioSessionState
from nudisetu.audio.vad import VoiceActivityDetector
from nudisetu.config import Settings, get_settings

logger = logging.getLogger("nudisetu.audio.router")

audio_router = APIRouter(tags=["Audio Streaming Gateway"])

_HANDSHAKE_FIELD_ERROR_MAP: Dict[str, str] = {
    "protocol_version": ERR_UNSUPPORTED_VERSION,
    "sample_rate": ERR_UNSUPPORTED_SAMPLE_RATE,
    "channels": ERR_UNSUPPORTED_CHANNELS,
    "encoding": ERR_UNSUPPORTED_ENCODING,
    "frame_duration_ms": ERR_UNSUPPORTED_FRAME_DURATION,
}


def _is_origin_allowed(origin: Optional[str], allowed_origins: List[str]) -> bool:
    """Validate client Origin header against allowed local development origins."""
    if origin is None:
        # Allow non-browser CLI/test clients that omit the Origin header
        return True

    normalized_origin = origin.strip().rstrip("/")
    if not normalized_origin or normalized_origin.lower() == "null":
        return False

    for allowed in allowed_origins:
        if normalized_origin == allowed.strip().rstrip("/"):
            return True
    return False


async def _finalize_session_stop(
    session_state: AudioSessionState,
    terminal_state: str,
    stop_recorded: bool,
) -> bool:
    """Stop active session state, purge in-memory frames, and persist completion metadata once."""
    speech_segments = session_state.vad.speech_segments_count if session_state.vad else 0
    speech_duration_ms = session_state.vad.total_speech_duration_ms if session_state.vad else 0

    if session_state.is_active:
        session_state.finalize_vad()
        speech_segments = session_state.vad.speech_segments_count if session_state.vad else speech_segments
        speech_duration_ms = session_state.vad.total_speech_duration_ms if session_state.vad else speech_duration_ms
        stopped_summary = session_state.stop()
        frames_received = stopped_summary.total_frames_received
        duration_sec = stopped_summary.total_duration_ms // 1000
    else:
        frames_received = session_state.frames_received
        duration_sec = (session_state.frames_received * 20) // 1000

    if session_state.is_initialized and not stop_recorded:
        await record_audio_session_stop(
            session_id=session_state.session_id,
            total_frames=frames_received,
            total_duration_seconds=duration_sec,
            terminal_state=terminal_state,
            speech_segments_count=speech_segments,
            total_speech_duration_ms=speech_duration_ms,
        )
        return True
    return stop_recorded


@audio_router.websocket("/ws/audio")
async def websocket_audio_endpoint(
    websocket: WebSocket,
    settings: Settings = Depends(get_settings),
) -> None:
    """WebSocket streaming audio gateway endpoint.
    
    Receives 20 ms 16 kHz mono PCM S16LE frames (648 bytes binary: 8-byte header + 640 bytes payload).
    Validates protocol version, format parameters, frame sequencing, and bounds in-memory buffers.
    """
    origin = websocket.headers.get("origin")
    if not _is_origin_allowed(origin, settings.cors_allowed_origins):
        logger.warning("Rejected WebSocket connection from unauthorized origin: %s", origin)
        await websocket.close(
            code=WS_CLOSE_POLICY_VIOLATION,
            reason="Forbidden origin: unauthorized cross-origin WebSocket request.",
        )
        return

    await websocket.accept()

    vad_detector = VoiceActivityDetector(
        session_id="pending",
        enabled=settings.vad_enabled,
        aggressiveness=settings.vad_aggressiveness,
        start_window_frames=settings.vad_start_window_frames,
        start_threshold=settings.vad_start_threshold,
        end_silence_frames=settings.vad_end_silence_frames,
        pre_roll_frames=settings.vad_pre_roll_frames,
    )
    session_state = AudioSessionState(
        ack_interval=settings.audio_ack_interval_frames,
        buffer_capacity=settings.audio_frame_buffer_capacity,
        max_duration_seconds=settings.max_audio_session_duration_seconds,
        vad=vad_detector,
    )
    stop_recorded = False
    terminal_state = "aborted"

    try:
        # Phase 1: Handshake
        initial_message = await asyncio.wait_for(
            websocket.receive(),
            timeout=float(settings.max_audio_session_duration_seconds),
        )
        if initial_message.get("type") == "websocket.disconnect":
            return

        if "text" not in initial_message or not initial_message["text"]:
            # Client sent binary or empty payload before completing handshake
            error_msg = AudioErrorMessage(
                error_code=ERR_AUDIO_BEFORE_HANDSHAKE,
                message="Expected text handshake message ('session_start'), but received binary or empty payload.",
            )
            await websocket.send_text(error_msg.model_dump_json())
            await websocket.close(code=WS_CLOSE_PROTOCOL_ERROR, reason="Handshake required")
            return

        raw_handshake = initial_message["text"]
        if len(raw_handshake.encode("utf-8")) > settings.max_audio_control_message_bytes:
            error_msg = AudioErrorMessage(
                error_code=ERR_INVALID_HANDSHAKE,
                message=(
                    f"Handshake payload exceeds maximum control message limit of "
                    f"{settings.max_audio_control_message_bytes} bytes."
                ),
            )
            await websocket.send_text(error_msg.model_dump_json())
            await websocket.close(code=WS_CLOSE_INVALID_PAYLOAD, reason="Oversized handshake message")
            return

        try:
            start_data = json.loads(raw_handshake)
            start_payload = SessionStartMessage.model_validate(start_data)
        except (json.JSONDecodeError, ValidationError) as e:
            if isinstance(e, ValidationError):
                clean_errors = [
                    {
                        "loc": [str(item) for item in err.get("loc", ())],
                        "msg": str(err.get("msg", "")),
                        "type": str(err.get("type", "")),
                    }
                    for err in e.errors()
                ]
                sub_codes = [
                    _HANDSHAKE_FIELD_ERROR_MAP[err["loc"][0]]
                    for err in clean_errors
                    if err["loc"] and err["loc"][0] in _HANDSHAKE_FIELD_ERROR_MAP
                ]
                error_details = {"errors": clean_errors, "error_codes": sub_codes}
            else:
                error_details = {"error": str(e)}

            error_msg = AudioErrorMessage(
                error_code=ERR_INVALID_HANDSHAKE,
                message="Invalid session start handshake parameters.",
                details=error_details,
            )
            await websocket.send_text(error_msg.model_dump_json())
            await websocket.close(
                code=WS_CLOSE_PROTOCOL_ERROR,
                reason="Invalid session handshake",
            )
            return

        # Initialize session state (generates UUID4 when session_id is omitted)
        session_state.initialize(session_id=start_payload.session_id)

        # Notify client of ready state
        ready_msg = SessionReadyMessage(
            session_id=session_state.session_id,
            vad_enabled=settings.vad_enabled,
            vad_aggressiveness=settings.vad_aggressiveness,
        )
        await websocket.send_text(ready_msg.model_dump_json())

        # Asynchronously record session start in database (fault-tolerant)
        await record_audio_session_start(
            session_id=session_state.session_id,
            channel="browser_simulator",
            protocol_version=start_payload.protocol_version,
        )

        # Phase 2: Audio streaming frame loop
        while True:
            remaining = session_state.remaining_seconds()
            if remaining <= 0.0:
                terminal_state = "timeout"
                err = AudioErrorMessage(
                    error_code=ERR_SESSION_TIMEOUT,
                    message=(
                        f"Audio session exceeded maximum allowed duration of "
                        f"{settings.max_audio_session_duration_seconds} seconds."
                    ),
                )
                await websocket.send_text(err.model_dump_json())
                stop_recorded = await _finalize_session_stop(session_state, terminal_state, stop_recorded)
                await websocket.close(code=WS_CLOSE_POLICY_VIOLATION, reason="Session duration limit reached")
                break

            try:
                message = await asyncio.wait_for(websocket.receive(), timeout=remaining)
            except asyncio.TimeoutError:
                terminal_state = "timeout"
                err = AudioErrorMessage(
                    error_code=ERR_SESSION_TIMEOUT,
                    message=(
                        f"Audio session exceeded maximum allowed duration of "
                        f"{settings.max_audio_session_duration_seconds} seconds."
                    ),
                )
                await websocket.send_text(err.model_dump_json())
                stop_recorded = await _finalize_session_stop(session_state, terminal_state, stop_recorded)
                await websocket.close(code=WS_CLOSE_POLICY_VIOLATION, reason="Session duration limit reached")
                break

            msg_type = message.get("type")
            if msg_type == "websocket.disconnect":
                break

            # Handle control text messages
            if "text" in message and message["text"] is not None:
                raw_text = message["text"]
                if len(raw_text.encode("utf-8")) > settings.max_audio_control_message_bytes:
                    terminal_state = "error"
                    err = AudioErrorMessage(
                        error_code=ERR_INVALID_CONTROL_MESSAGE,
                        message=(
                            f"Control message exceeds limit of "
                            f"{settings.max_audio_control_message_bytes} bytes."
                        ),
                    )
                    await websocket.send_text(err.model_dump_json())
                    stop_recorded = await _finalize_session_stop(session_state, terminal_state, stop_recorded)
                    await websocket.close(code=WS_CLOSE_INVALID_PAYLOAD, reason="Oversized control message")
                    break

                try:
                    text_data = json.loads(raw_text)
                    if isinstance(text_data, dict) and text_data.get("type") == MSG_SESSION_STOP:
                        SessionStopMessage.model_validate(text_data)
                        final_vad_event = session_state.finalize_vad()
                        if final_vad_event is not None:
                            await websocket.send_text(final_vad_event.model_dump_json())

                        speech_segments = session_state.vad.speech_segments_count if session_state.vad else 0
                        speech_duration_ms = session_state.vad.total_speech_duration_ms if session_state.vad else 0
                        stopped_summary = session_state.stop()
                        await websocket.send_text(stopped_summary.model_dump_json())

                        terminal_state = "completed"
                        duration_sec = stopped_summary.total_duration_ms // 1000
                        await record_audio_session_stop(
                            session_id=session_state.session_id,
                            total_frames=stopped_summary.total_frames_received,
                            total_duration_seconds=duration_sec,
                            terminal_state="completed",
                            speech_segments_count=speech_segments,
                            total_speech_duration_ms=speech_duration_ms,
                        )
                        stop_recorded = True

                        await websocket.close(code=WS_CLOSE_NORMAL, reason="Session stopped by client")
                        break

                    terminal_state = "error"
                    err = AudioErrorMessage(
                        error_code=ERR_INVALID_CONTROL_MESSAGE,
                        message="Unsupported or invalid control message during active streaming.",
                    )
                    await websocket.send_text(err.model_dump_json())
                    stop_recorded = await _finalize_session_stop(session_state, terminal_state, stop_recorded)
                    await websocket.close(code=WS_CLOSE_PROTOCOL_ERROR, reason="Invalid control message")
                    break
                except (json.JSONDecodeError, ValidationError):
                    logger.warning("Received invalid JSON control message during audio streaming")
                    terminal_state = "error"
                    err = AudioErrorMessage(
                        error_code=ERR_INVALID_CONTROL_MESSAGE,
                        message="Malformed JSON control message.",
                    )
                    await websocket.send_text(err.model_dump_json())
                    stop_recorded = await _finalize_session_stop(session_state, terminal_state, stop_recorded)
                    await websocket.close(code=WS_CLOSE_PROTOCOL_ERROR, reason="Invalid control message")
                    break

            # Handle binary audio frames
            if "bytes" in message and message["bytes"] is not None:
                raw_bytes = message["bytes"]

                if len(raw_bytes) > settings.max_audio_frame_size_bytes:
                    terminal_state = "error"
                    err = AudioErrorMessage(
                        error_code=ERR_OVERSIZED_FRAME,
                        message=f"Frame size {len(raw_bytes)} bytes exceeds limit of {settings.max_audio_frame_size_bytes} bytes.",
                    )
                    await websocket.send_text(err.model_dump_json())
                    stop_recorded = await _finalize_session_stop(session_state, terminal_state, stop_recorded)
                    await websocket.close(code=WS_CLOSE_INVALID_PAYLOAD, reason="Oversized frame")
                    break

                try:
                    frame = parse_audio_frame(
                        raw_bytes,
                        max_frame_size_bytes=settings.max_audio_frame_size_bytes,
                    )
                    ack = session_state.process_frame(frame)
                    if ack is not None:
                        await websocket.send_text(ack.model_dump_json())

                    try:
                        vad_event = session_state.process_vad(frame)
                        if vad_event is not None:
                            await websocket.send_text(vad_event.model_dump_json())
                    except AudioFrameValidationError:
                        raise
                    except Exception as vad_exc:
                        logger.warning("VAD processing error in session %s: %s", session_state.session_id, str(vad_exc))
                        vad_err = AudioErrorMessage(
                            error_code=ERR_VAD_PROCESSING_ERROR,
                            message="Voice activity detection processing failed.",
                        )
                        await websocket.send_text(vad_err.model_dump_json())
                except AudioFrameValidationError as e:
                    terminal_state = "timeout" if e.error_code == ERR_SESSION_TIMEOUT else "error"
                    err = AudioErrorMessage(
                        error_code=e.error_code,
                        message=e.message,
                    )
                    await websocket.send_text(err.model_dump_json())
                    stop_recorded = await _finalize_session_stop(session_state, terminal_state, stop_recorded)
                    if e.error_code == ERR_SESSION_TIMEOUT:
                        close_code = WS_CLOSE_POLICY_VIOLATION
                    elif "PAYLOAD" in e.error_code or "HEADER" in e.error_code or "SAMPLE_COUNT" in e.error_code:
                        close_code = WS_CLOSE_INVALID_PAYLOAD
                    else:
                        close_code = WS_CLOSE_PROTOCOL_ERROR
                    await websocket.close(code=close_code, reason=e.message[:120])
                    break

    except asyncio.TimeoutError:
        logger.info("Audio WebSocket handshake timed out before initialization")
        try:
            err = AudioErrorMessage(
                error_code=ERR_SESSION_TIMEOUT,
                message="WebSocket handshake timed out.",
            )
            await websocket.send_text(err.model_dump_json())
            await websocket.close(code=WS_CLOSE_POLICY_VIOLATION, reason="Handshake timeout")
        except Exception:
            pass
    except WebSocketDisconnect:
        logger.info("Client disconnected from audio session %s", session_state.session_id)
    except Exception as e:
        logger.exception("Unexpected error in audio WebSocket session: %s", str(e))
        terminal_state = "error"
        try:
            await websocket.close(code=WS_CLOSE_INTERNAL_ERROR, reason="Internal server error")
        except Exception:
            pass
    finally:
        await _finalize_session_stop(session_state, terminal_state, stop_recorded)
