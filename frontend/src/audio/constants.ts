/**
 * Canonical audio transport protocol constants for NudiSetu Browser Voice Simulator.
 */

export const AUDIO_PROTOCOL_VERSION = '1.0.0';
export const AUDIO_SAMPLE_RATE = 16000;
export const AUDIO_CHANNELS = 1;
export const AUDIO_ENCODING = 'pcm_s16le';
export const AUDIO_FRAME_DURATION_MS = 20;
export const AUDIO_SAMPLES_PER_FRAME = 320;
export const AUDIO_BYTES_PER_SAMPLE = 2;
export const AUDIO_PAYLOAD_BYTES = 640;
export const AUDIO_HEADER_BYTES = 8;
export const AUDIO_TOTAL_FRAME_BYTES = 648;

export const DEFAULT_WS_URL = 'ws://127.0.0.1:8000/ws/audio';

// Control message types
export const MSG_SESSION_START = 'session_start';
export const MSG_SESSION_READY = 'session_ready';
export const MSG_SESSION_STOP = 'session_stop';
export const MSG_SESSION_STOPPED = 'session_stopped';
export const MSG_ACK = 'ack';
export const MSG_SPEECH_STARTED = 'speech_started';
export const MSG_SPEECH_ENDED = 'speech_ended';
export const MSG_ERROR = 'error';
