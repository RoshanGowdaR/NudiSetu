import { describe, expect, it } from 'vitest';
import { MSG_SPEECH_ENDED, MSG_SPEECH_STARTED } from '../constants';
import { parseVadServerEvent, VadTracker } from '../vadEvents';

describe('VAD Server Event Parsing and State Tracker', () => {
  it('parses valid speech_started and speech_ended events', () => {
    const startRaw = {
      type: MSG_SPEECH_STARTED,
      session_id: 'sess-123',
      sequence_number: 12,
      event_index: 1,
      timestamp: '2026-12-17T18:00:00Z',
    };
    const parsedStart = parseVadServerEvent(startRaw);
    expect(parsedStart).not.toBeNull();
    expect(parsedStart?.type).toBe(MSG_SPEECH_STARTED);
    expect(parsedStart?.sequence_number).toBe(12);

    const endRaw = {
      type: MSG_SPEECH_ENDED,
      session_id: 'sess-123',
      sequence_number: 45,
      event_index: 2,
      speech_duration_ms: 360,
      total_speech_duration_ms: 360,
      speech_segments_count: 1,
    };
    const parsedEnd = parseVadServerEvent(endRaw);
    expect(parsedEnd).not.toBeNull();
    expect(parsedEnd?.type).toBe(MSG_SPEECH_ENDED);
    if (parsedEnd?.type === MSG_SPEECH_ENDED) {
      expect(parsedEnd.speech_segments_count).toBe(1);
      expect(parsedEnd.total_speech_duration_ms).toBe(360);
    }
  });

  it('ignores non-VAD control messages cleanly', () => {
    expect(parseVadServerEvent({ type: 'ack', frames_received: 25 })).toBeNull();
  });

  it('rejects malformed VAD events with explicit errors', () => {
    expect(() =>
      parseVadServerEvent({
        type: MSG_SPEECH_STARTED,
        session_id: '',
        sequence_number: 0,
        event_index: 1,
      })
    ).toThrow();

    expect(() =>
      parseVadServerEvent({
        type: MSG_SPEECH_STARTED,
        session_id: 'sess-1',
        sequence_number: -1,
        event_index: 1,
      })
    ).toThrow();

    expect(() =>
      parseVadServerEvent({
        type: MSG_SPEECH_ENDED,
        session_id: 'sess-1',
        sequence_number: 10,
        event_index: 2,
        speech_duration_ms: -5,
        total_speech_duration_ms: 100,
        speech_segments_count: 1,
      })
    ).toThrow();
  });

  it('tracks VAD state transitions across multiple speech segments and resets cleanly', () => {
    const tracker = new VadTracker();
    expect(tracker.getSnapshot().vadState).toBe('idle');

    tracker.initialize(true, 1);
    expect(tracker.getSnapshot().vadState).toBe('silence');
    expect(tracker.getSnapshot().vadAggressiveness).toBe(1);

    const s1 = tracker.applyEvent({
      type: MSG_SPEECH_STARTED,
      session_id: 'sess-1',
      sequence_number: 5,
      event_index: 1,
    });
    expect(s1.vadState).toBe('speech_detected');
    expect(s1.speechSegmentsCount).toBe(1);
    expect(s1.lastVadEventSeq).toBe(5);

    const e1 = tracker.applyEvent({
      type: MSG_SPEECH_ENDED,
      session_id: 'sess-1',
      sequence_number: 30,
      event_index: 2,
      speech_duration_ms: 200,
      total_speech_duration_ms: 200,
      speech_segments_count: 1,
    });
    expect(e1.vadState).toBe('speech_ended');
    expect(e1.totalSpeechDurationMs).toBe(200);

    const s2 = tracker.applyEvent({
      type: MSG_SPEECH_STARTED,
      session_id: 'sess-1',
      sequence_number: 40,
      event_index: 3,
    });
    expect(s2.vadState).toBe('speech_detected');
    expect(s2.speechSegmentsCount).toBe(2);

    tracker.markStopped();
    const afterStop = tracker.getSnapshot();
    expect(afterStop.vadState).toBe('idle');
    expect(afterStop.speechSegmentsCount).toBe(2);
    expect(afterStop.totalSpeechDurationMs).toBe(200);
    expect(afterStop.lastVadEventSeq).toBe(40);
    expect(afterStop.vadAggressiveness).toBe(1);

    // Only reset/re-initialize when a new session starts
    tracker.reset();
    const afterReset = tracker.getSnapshot();
    expect(afterReset.vadState).toBe('idle');
    expect(afterReset.speechSegmentsCount).toBe(0);
    expect(afterReset.totalSpeechDurationMs).toBe(0);
    expect(afterReset.lastVadEventSeq).toBeNull();
  });
});
