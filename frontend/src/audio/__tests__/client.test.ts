import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AudioStreamingClient, TransportMetrics } from '../client';
import {
  MSG_ACK,
  MSG_SESSION_READY,
  MSG_SESSION_START,
  MSG_SESSION_STOP,
  MSG_SESSION_STOPPED,
  MSG_SPEECH_ENDED,
  MSG_SPEECH_STARTED,
} from '../constants';

class MockWebSocket {
  static OPEN = 1;
  static CONNECTING = 0;
  static CLOSING = 2;
  static CLOSED = 3;
  static instances: MockWebSocket[] = [];

  public binaryType: string = 'blob';
  public readyState: number = MockWebSocket.CONNECTING;
  public bufferedAmount: number = 0;
  public sentMessages: Array<string | ArrayBuffer> = [];
  public onmessage: ((event: MessageEvent) => void) | null = null;
  public onclose: ((event: CloseEvent) => void) | null = null;
  public onerror: ((event: Event) => void) | null = null;
  private listeners: Map<string, Set<(event: unknown) => void>> = new Map();

  constructor(public readonly url: string) {
    MockWebSocket.instances.push(this);
    queueMicrotask(() => {
      this.readyState = MockWebSocket.OPEN;
      this.emit('open', {});
    });
  }

  public addEventListener(type: string, cb: (event: unknown) => void): void {
    if (!this.listeners.has(type)) this.listeners.set(type, new Set());
    this.listeners.get(type)!.add(cb);
  }

  public removeEventListener(type: string, cb: (event: unknown) => void): void {
    this.listeners.get(type)?.delete(cb);
  }

  private emit(type: string, event: unknown): void {
    if (type === 'message') this.onmessage?.(event as MessageEvent);
    if (type === 'close') this.onclose?.(event as CloseEvent);
    if (type === 'error') this.onerror?.(event as Event);
    for (const cb of this.listeners.get(type) ?? []) {
      cb(event);
    }
  }

  public send(data: string | ArrayBuffer): void {
    this.sentMessages.push(data);
    if (typeof data === 'string') {
      const parsed = JSON.parse(data);
      if (parsed.type === MSG_SESSION_START) {
        queueMicrotask(() => {
          this.emit('message', {
            data: JSON.stringify({
              type: MSG_SESSION_READY,
              session_id: parsed.session_id || 'server-uuid-1',
              vad_enabled: true,
              vad_aggressiveness: 1,
            }),
          });
        });
      } else if (parsed.type === MSG_SESSION_STOP) {
        queueMicrotask(() => {
          this.emit('message', {
            data: JSON.stringify({
              type: MSG_SESSION_STOPPED,
              session_id: 'server-uuid-1',
              total_frames_received: 50,
              total_bytes_received: 32400,
              total_duration_ms: 1000,
            }),
          });
        });
      }
    }
  }

  public simulateServerJson(payload: Record<string, unknown>): void {
    this.emit('message', { data: JSON.stringify(payload) });
  }

  public simulateUnexpectedClose(code: number = 1006, reason: string = 'Abnormal closure'): void {
    this.readyState = MockWebSocket.CLOSED;
    this.emit('close', { code, reason });
  }

  public close(code: number = 1000, reason: string = ''): void {
    this.readyState = MockWebSocket.CLOSED;
    this.emit('close', { code, reason });
  }
}

describe('AudioStreamingClient VAD Metrics Retention & Lifecycle', () => {
  let trackStopSpy: ReturnType<typeof vi.fn>;
  let audioContextCloseSpy: ReturnType<typeof vi.fn>;
  let workletPortOnMessage: ((event: MessageEvent) => void) | null = null;
  let workletDisconnectSpy: ReturnType<typeof vi.fn>;
  let sourceDisconnectSpy: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    MockWebSocket.instances = [];
    trackStopSpy = vi.fn();
    audioContextCloseSpy = vi.fn().mockResolvedValue(undefined);
    workletDisconnectSpy = vi.fn();
    sourceDisconnectSpy = vi.fn();
    workletPortOnMessage = null;

    class MockAudioContext {
      public sampleRate = 48000;
      public state = 'running';
      public audioWorklet = {
        addModule: vi.fn().mockResolvedValue(undefined),
      };
      public createMediaStreamSource = vi.fn(() => ({
        connect: vi.fn(),
        disconnect: sourceDisconnectSpy,
      }));
      public close = audioContextCloseSpy.mockImplementation(() => {
        this.state = 'closed';
        return Promise.resolve();
      });
    }

    vi.stubGlobal('WebSocket', MockWebSocket);
    vi.stubGlobal('AudioContext', MockAudioContext);
    vi.stubGlobal('window', {
      AudioContext: MockAudioContext,
      setInterval: globalThis.setInterval.bind(globalThis),
      clearInterval: globalThis.clearInterval.bind(globalThis),
      setTimeout: globalThis.setTimeout.bind(globalThis),
    });
    vi.stubGlobal('navigator', {
      mediaDevices: {
        getUserMedia: vi.fn().mockResolvedValue({
          getTracks: () => [{ id: 'mic-1', label: 'Mock Mic', stop: trackStopSpy }],
        }),
      },
    });
    vi.stubGlobal(
      'AudioWorkletNode',
      class {
        public port = {
          set onmessage(fn: ((ev: MessageEvent) => void) | null) {
            workletPortOnMessage = fn;
          },
          get onmessage() {
            return workletPortOnMessage;
          },
          postMessage: vi.fn((msg: { type: string }) => {
            if (msg?.type === 'stop') {
              workletPortOnMessage?.({ data: { type: 'stopped' } } as MessageEvent);
            }
          }),
        };
        public disconnect = workletDisconnectSpy;
      }
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('preserves final VAD and transport metrics after stopSession and cleans up hardware', async () => {
    let latestMetrics: TransportMetrics | null = null;
    const client = new AudioStreamingClient({
      onMetrics: (m) => {
        latestMetrics = m;
      },
    });

    await client.startSession();
    const ws = MockWebSocket.instances[0];

    // Send 2 worklet audio frames (320 samples each)
    const pcm = new Int16Array(320).buffer;
    workletPortOnMessage?.({ data: { type: 'frame', pcmBuffer: pcm.slice(0), rms: 0.2 } } as MessageEvent);
    workletPortOnMessage?.({ data: { type: 'frame', pcmBuffer: pcm.slice(0), rms: 0.3 } } as MessageEvent);

    // Simulate server ack + speech_started + speech_ended
    ws.simulateServerJson({
      type: MSG_ACK,
      session_id: 'server-uuid-1',
      sequence_number: 1,
      frames_received: 25,
      total_bytes_received: 16200,
      duration_ms: 500,
    });
    ws.simulateServerJson({
      type: MSG_SPEECH_STARTED,
      session_id: 'server-uuid-1',
      sequence_number: 5,
      event_index: 1,
    });
    ws.simulateServerJson({
      type: MSG_SPEECH_ENDED,
      session_id: 'server-uuid-1',
      sequence_number: 30,
      event_index: 2,
      speech_duration_ms: 640,
      total_speech_duration_ms: 640,
      speech_segments_count: 1,
    });

    await client.stopSession();

    expect(client.getConnectionStatus()).toBe('disconnected');
    expect(client.getAudioSessionStatus()).toBe('stopped');
    expect(trackStopSpy).toHaveBeenCalledTimes(1);
    expect(audioContextCloseSpy).toHaveBeenCalledTimes(1);
    expect(workletDisconnectSpy).toHaveBeenCalledTimes(1);
    expect(sourceDisconnectSpy).toHaveBeenCalledTimes(1);

    // Metrics must remain visible after stop
    expect(latestMetrics).not.toBeNull();
    expect(latestMetrics!.vadState).toBe('idle');
    expect(latestMetrics!.speechSegmentsCount).toBe(1);
    expect(latestMetrics!.totalSpeechDurationMs).toBe(640);
    expect(latestMetrics!.lastVadEventSeq).toBe(30);
    expect(latestMetrics!.framesSent).toBe(2);
    expect(latestMetrics!.framesAcknowledged).toBe(25);
    expect(latestMetrics!.serverFramesReceived).toBe(50);
    expect(latestMetrics!.framesDropped).toBe(0);
  });

  it('resets all metrics when a new session starts with zero stale data carried over', async () => {
    const snapshots: TransportMetrics[] = [];
    const client = new AudioStreamingClient({
      onMetrics: (m) => snapshots.push(m),
    });

    await client.startSession();
    const ws1 = MockWebSocket.instances[0];
    ws1.simulateServerJson({
      type: MSG_ACK,
      session_id: 'server-uuid-1',
      sequence_number: 24,
      frames_received: 25,
      total_bytes_received: 16200,
      duration_ms: 500,
    });
    ws1.simulateServerJson({
      type: MSG_SPEECH_STARTED,
      session_id: 'server-uuid-1',
      sequence_number: 10,
      event_index: 1,
    });
    ws1.simulateServerJson({
      type: MSG_SPEECH_ENDED,
      session_id: 'server-uuid-1',
      sequence_number: 25,
      event_index: 2,
      speech_duration_ms: 300,
      total_speech_duration_ms: 300,
      speech_segments_count: 1,
    });
    await client.stopSession();

    const postStop = snapshots[snapshots.length - 1];
    expect(postStop.speechSegmentsCount).toBe(1);
    expect(postStop.totalSpeechDurationMs).toBe(300);

    // Begin Session 2 and confirm metrics reset immediately before new events arrive
    await client.startSession();
    const session2Start = snapshots[snapshots.length - 1];
    expect(session2Start.framesSent).toBe(0);
    expect(session2Start.framesAcknowledged).toBe(0);
    expect(session2Start.serverFramesReceived).toBeNull();
    expect(session2Start.bytesSent).toBe(0);
    expect(session2Start.framesDropped).toBe(0);
    expect(session2Start.speechSegmentsCount).toBe(0);
    expect(session2Start.totalSpeechDurationMs).toBe(0);
    expect(session2Start.lastVadEventSeq).toBeNull();
    expect(session2Start.vadState).toBe('silence');

    await client.stopSession();
  });

  it('cleans up hardware and preserves metrics on unexpected WebSocket disconnect', async () => {
    let latestMetrics: TransportMetrics | null = null;
    const errors: string[] = [];
    const client = new AudioStreamingClient({
      onMetrics: (m) => {
        latestMetrics = m;
      },
      onError: (err) => errors.push(err),
    });

    await client.startSession();
    const ws = MockWebSocket.instances[0];
    ws.simulateServerJson({
      type: MSG_SPEECH_STARTED,
      session_id: 'server-uuid-1',
      sequence_number: 4,
      event_index: 1,
    });
    ws.simulateServerJson({
      type: MSG_SPEECH_ENDED,
      session_id: 'server-uuid-1',
      sequence_number: 22,
      event_index: 2,
      speech_duration_ms: 180,
      total_speech_duration_ms: 180,
      speech_segments_count: 1,
    });

    ws.simulateUnexpectedClose(1006, 'Network dropped');
    await Promise.resolve();

    expect(client.getConnectionStatus()).toBe('error');
    expect(client.getAudioSessionStatus()).toBe('error');
    expect(errors.some((e) => e.includes('1006'))).toBe(true);
    expect(trackStopSpy).toHaveBeenCalledTimes(1);
    expect(audioContextCloseSpy).toHaveBeenCalledTimes(1);
    expect(latestMetrics!.vadState).toBe('idle');
    expect(latestMetrics!.speechSegmentsCount).toBe(1);
    expect(latestMetrics!.totalSpeechDurationMs).toBe(180);
  });

  it('handles microphone permission error cleanly without leaking sessions', async () => {
    const errors: string[] = [];
    vi.stubGlobal('navigator', {
      mediaDevices: {
        getUserMedia: vi
          .fn()
          .mockRejectedValue(Object.assign(new Error('Permission denied'), { name: 'NotAllowedError' })),
      },
    });
    // Use DOMException for NotAllowedError check
    const domErr = new DOMException('Denied', 'NotAllowedError');
    vi.stubGlobal('navigator', {
      mediaDevices: {
        getUserMedia: vi.fn().mockRejectedValue(domErr),
      },
    });

    const client = new AudioStreamingClient({
      onError: (err) => errors.push(err),
    });

    await expect(client.startSession()).rejects.toThrow();
    expect(client.getMicPermissionStatus()).toBe('denied');
    expect(client.getAudioSessionStatus()).toBe('error');
    expect(MockWebSocket.instances.length).toBe(0);
    expect(errors.length).toBeGreaterThan(0);
  });
});
