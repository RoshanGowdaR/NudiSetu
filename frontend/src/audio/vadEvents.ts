/**
 * Server-side Voice Activity Detection (VAD) WebSocket event parsing and state tracking.
 */

import { MSG_SPEECH_ENDED, MSG_SPEECH_STARTED } from './constants';

export type VadStatus = 'idle' | 'silence' | 'speech_detected' | 'speech_ended';

export interface SpeechStartedEvent {
  type: typeof MSG_SPEECH_STARTED;
  session_id: string;
  sequence_number: number;
  event_index: number;
  timestamp?: string;
}

export interface SpeechEndedEvent {
  type: typeof MSG_SPEECH_ENDED;
  session_id: string;
  sequence_number: number;
  event_index: number;
  speech_duration_ms: number;
  total_speech_duration_ms: number;
  speech_segments_count: number;
  timestamp?: string;
}

export type VadServerEvent = SpeechStartedEvent | SpeechEndedEvent;

export interface VadStateSnapshot {
  vadEnabled: boolean;
  vadAggressiveness: number | null;
  vadState: VadStatus;
  speechSegmentsCount: number;
  totalSpeechDurationMs: number;
  lastVadEventSeq: number | null;
}

function isNonNegativeInt(val: unknown): val is number {
  return typeof val === 'number' && Number.isInteger(val) && val >= 0;
}

/**
 * Validates and parses a raw server JSON object as a VAD transition event.
 * Returns null if the message type is not a VAD event, or throws on malformed VAD fields.
 */
export function parseVadServerEvent(data: Record<string, unknown>): VadServerEvent | null {
  const msgType = data.type;
  if (msgType !== MSG_SPEECH_STARTED && msgType !== MSG_SPEECH_ENDED) {
    return null;
  }

  if (typeof data.session_id !== 'string' || data.session_id.trim().length === 0) {
    throw new Error('Malformed VAD event: missing or invalid session_id');
  }
  if (!isNonNegativeInt(data.sequence_number)) {
    throw new Error('Malformed VAD event: sequence_number must be a non-negative integer');
  }
  if (!isNonNegativeInt(data.event_index) || data.event_index < 1) {
    throw new Error('Malformed VAD event: event_index must be a positive integer');
  }

  if (msgType === MSG_SPEECH_STARTED) {
    return {
      type: MSG_SPEECH_STARTED,
      session_id: data.session_id,
      sequence_number: data.sequence_number,
      event_index: data.event_index,
      timestamp: typeof data.timestamp === 'string' ? data.timestamp : undefined,
    };
  }

  if (!isNonNegativeInt(data.speech_duration_ms)) {
    throw new Error('Malformed speech_ended event: speech_duration_ms must be non-negative integer');
  }
  if (!isNonNegativeInt(data.total_speech_duration_ms)) {
    throw new Error(
      'Malformed speech_ended event: total_speech_duration_ms must be non-negative integer'
    );
  }
  if (!isNonNegativeInt(data.speech_segments_count)) {
    throw new Error(
      'Malformed speech_ended event: speech_segments_count must be non-negative integer'
    );
  }

  return {
    type: MSG_SPEECH_ENDED,
    session_id: data.session_id,
    sequence_number: data.sequence_number,
    event_index: data.event_index,
    speech_duration_ms: data.speech_duration_ms,
    total_speech_duration_ms: data.total_speech_duration_ms,
    speech_segments_count: data.speech_segments_count,
    timestamp: typeof data.timestamp === 'string' ? data.timestamp : undefined,
  };
}

/**
 * Stateful tracker for VAD session metrics and UI state transitions.
 */
export class VadTracker {
  private vadEnabled: boolean = true;
  private vadAggressiveness: number | null = null;
  private vadState: VadStatus = 'idle';
  private speechSegmentsCount: number = 0;
  private totalSpeechDurationMs: number = 0;
  private lastVadEventSeq: number | null = null;

  public initialize(vadEnabled: boolean = true, vadAggressiveness: number | null = 1): void {
    this.vadEnabled = vadEnabled;
    this.vadAggressiveness = vadAggressiveness;
    this.vadState = vadEnabled ? 'silence' : 'idle';
    this.speechSegmentsCount = 0;
    this.totalSpeechDurationMs = 0;
    this.lastVadEventSeq = null;
  }

  public applyEvent(event: VadServerEvent): VadStateSnapshot {
    this.lastVadEventSeq = event.sequence_number;
    if (event.type === MSG_SPEECH_STARTED) {
      this.vadState = 'speech_detected';
      // Optimistically show segment count immediately while speech is active
      if (event.event_index > 0) {
        this.speechSegmentsCount = Math.max(this.speechSegmentsCount + 1, 1);
      }
    } else {
      this.vadState = 'speech_ended';
      this.speechSegmentsCount = event.speech_segments_count;
      this.totalSpeechDurationMs = event.total_speech_duration_ms;
    }
    return this.getSnapshot();
  }

  public markStopped(): VadStateSnapshot {
    this.vadState = 'idle';
    return this.getSnapshot();
  }

  public reset(): void {
    this.vadEnabled = true;
    this.vadAggressiveness = null;
    this.vadState = 'idle';
    this.speechSegmentsCount = 0;
    this.totalSpeechDurationMs = 0;
    this.lastVadEventSeq = null;
  }

  public getSnapshot(): VadStateSnapshot {
    return {
      vadEnabled: this.vadEnabled,
      vadAggressiveness: this.vadAggressiveness,
      vadState: this.vadState,
      speechSegmentsCount: this.speechSegmentsCount,
      totalSpeechDurationMs: this.totalSpeechDurationMs,
      lastVadEventSeq: this.lastVadEventSeq,
    };
  }
}
