/**
 * WebSocket Audio Streaming Client and Microphone Pipeline for NudiSetu Browser Voice Simulator.
 */

import {
  AUDIO_CHANNELS,
  AUDIO_ENCODING,
  AUDIO_FRAME_DURATION_MS,
  AUDIO_PROTOCOL_VERSION,
  AUDIO_SAMPLES_PER_FRAME,
  AUDIO_SAMPLE_RATE,
  DEFAULT_WS_URL,
  MSG_ACK,
  MSG_ERROR,
  MSG_SESSION_READY,
  MSG_SESSION_START,
  MSG_SESSION_STOP,
  MSG_SESSION_STOPPED,
  MSG_SPEECH_ENDED,
  MSG_SPEECH_STARTED,
} from './constants';
import { BackpressureFrameTransmitter } from './framePacker';
import { parseVadServerEvent, VadStatus, VadTracker } from './vadEvents';

export type ConnectionStatus =
  | 'disconnected'
  | 'connecting'
  | 'handshake'
  | 'connected'
  | 'stopping'
  | 'error';

export type MicPermissionStatus =
  | 'prompt'
  | 'requesting'
  | 'granted'
  | 'denied'
  | 'unavailable'
  | 'error';

export type AudioSessionStatus =
  | 'idle'
  | 'starting'
  | 'active'
  | 'stopping'
  | 'stopped'
  | 'error';

export interface TransportMetrics {
  framesSent: number;
  framesAcknowledged: number;
  serverFramesReceived: number | null;
  bytesSent: number;
  framesDropped: number;
  lastAckSequence: number | null;
  serverDurationMs: number;
  clientDurationSeconds: number;
  sampleRate: number;
  hardwareSampleRate: number;
  encoding: string;
  vadEnabled: boolean;
  vadAggressiveness: number | null;
  vadState: VadStatus;
  speechSegmentsCount: number;
  totalSpeechDurationMs: number;
  lastVadEventSeq: number | null;
}

export interface AudioClientCallbacks {
  onConnectionStatusChange?: (status: ConnectionStatus) => void;
  onMicPermissionChange?: (status: MicPermissionStatus) => void;
  onAudioSessionStatusChange?: (status: AudioSessionStatus) => void;
  onMetrics?: (metrics: TransportMetrics) => void;
  onAudioLevel?: (level: number) => void;
  onError?: (error: string) => void;
  onLog?: (message: string) => void;
}

const MAX_WS_BUFFERED_AMOUNT_BYTES = 16384; // ~25 frames (500 ms) backpressure threshold
const MAX_OUTGOING_QUEUE_FRAMES = 25;
const WORKLET_MAX_BUFFERED_SAMPLES = 3200; // 200 ms at 16 kHz

export class AudioStreamingClient {
  private ws: WebSocket | null = null;
  private audioContext: AudioContext | null = null;
  private mediaStream: MediaStream | null = null;
  private workletNode: AudioWorkletNode | null = null;
  private sourceNode: MediaStreamAudioSourceNode | null = null;

  private readonly transmitter: BackpressureFrameTransmitter =
    new BackpressureFrameTransmitter(MAX_WS_BUFFERED_AMOUNT_BYTES, MAX_OUTGOING_QUEUE_FRAMES, 0);
  private readonly vadTracker: VadTracker = new VadTracker();

  private connectionStatus: ConnectionStatus = 'disconnected';
  private micPermissionStatus: MicPermissionStatus = 'prompt';
  private audioSessionStatus: AudioSessionStatus = 'idle';
  private callbacks: AudioClientCallbacks;

  private isStreamingAllowed: boolean = false;
  private isStopping: boolean = false;

  private framesSent: number = 0;
  private framesAcknowledged: number = 0;
  private serverFramesReceived: number | null = null;
  private bytesSent: number = 0;
  private framesDropped: number = 0;
  private lastAckSequence: number | null = null;
  private serverDurationMs: number = 0;
  private startTime: number = 0;
  private durationInterval: number | null = null;
  private hardwareSampleRate: number = 0;

  constructor(callbacks: AudioClientCallbacks = {}) {
    this.callbacks = callbacks;
  }

  private setConnectionStatus(status: ConnectionStatus): void {
    this.connectionStatus = status;
    this.callbacks.onConnectionStatusChange?.(status);
  }

  private setMicPermissionStatus(status: MicPermissionStatus): void {
    this.micPermissionStatus = status;
    this.callbacks.onMicPermissionChange?.(status);
  }

  private setAudioSessionStatus(status: AudioSessionStatus): void {
    this.audioSessionStatus = status;
    this.callbacks.onAudioSessionStatusChange?.(status);
  }

  public getConnectionStatus(): ConnectionStatus {
    return this.connectionStatus;
  }

  public getMicPermissionStatus(): MicPermissionStatus {
    return this.micPermissionStatus;
  }

  public getAudioSessionStatus(): AudioSessionStatus {
    return this.audioSessionStatus;
  }

  private log(message: string): void {
    this.callbacks.onLog?.(`[${new Date().toLocaleTimeString()}] ${message}`);
  }

  private emitMetrics(): void {
    const elapsedSeconds =
      this.startTime > 0 ? Math.floor((Date.now() - this.startTime) / 1000) : 0;
    const vadSnap = this.vadTracker.getSnapshot();
    this.callbacks.onMetrics?.({
      framesSent: this.framesSent,
      framesAcknowledged: this.framesAcknowledged,
      serverFramesReceived: this.serverFramesReceived,
      bytesSent: this.bytesSent,
      framesDropped: this.framesDropped,
      lastAckSequence: this.lastAckSequence,
      serverDurationMs: this.serverDurationMs,
      clientDurationSeconds: elapsedSeconds,
      sampleRate: AUDIO_SAMPLE_RATE,
      hardwareSampleRate: this.hardwareSampleRate,
      encoding: AUDIO_ENCODING,
      vadEnabled: vadSnap.vadEnabled,
      vadAggressiveness: vadSnap.vadAggressiveness,
      vadState: vadSnap.vadState,
      speechSegmentsCount: vadSnap.speechSegmentsCount,
      totalSpeechDurationMs: vadSnap.totalSpeechDurationMs,
      lastVadEventSeq: vadSnap.lastVadEventSeq,
    });
  }

  private resetMetrics(): void {
    this.framesSent = 0;
    this.framesAcknowledged = 0;
    this.serverFramesReceived = null;
    this.bytesSent = 0;
    this.framesDropped = 0;
    this.lastAckSequence = null;
    this.serverDurationMs = 0;
    this.startTime = 0;
    this.hardwareSampleRate = 0;
    this.transmitter.reset(0);
    this.vadTracker.reset();
    this.emitMetrics();
  }

  private transmitPcmFrame(pcmBuffer: ArrayBuffer, isFinalFlushedFrame: boolean): void {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return;
    if (!this.isStreamingAllowed) return;
    if (this.isStopping && !isFinalFlushedFrame) return;

    const pcmInt16 = new Int16Array(pcmBuffer);
    if (pcmInt16.length !== AUDIO_SAMPLES_PER_FRAME) return;

    const wsRef = this.ws;
    const result = this.transmitter.enqueueAndFlush(
      pcmInt16,
      () => wsRef.bufferedAmount,
      (binaryPacket) => wsRef.send(binaryPacket)
    );

    this.framesSent += result.sent;
    this.bytesSent += result.bytesSent;
    if (result.dropped > 0) {
      this.framesDropped += result.dropped;
      this.log(`Backpressure: dropped ${result.dropped} audio frame(s) while preserving sequence`);
    }
    this.emitMetrics();
  }

  /**
   * Start microphone capture and WebSocket streaming session.
   */
  public async startSession(wsUrl: string = DEFAULT_WS_URL): Promise<void> {
    if (
      this.audioSessionStatus === 'starting' ||
      this.audioSessionStatus === 'active' ||
      this.audioSessionStatus === 'stopping'
    ) {
      throw new Error(`Cannot start session in status '${this.audioSessionStatus}'`);
    }

    this.isStopping = false;
    this.isStreamingAllowed = false;
    this.resetMetrics();

    this.setAudioSessionStatus('starting');

    try {
      // 1. Request microphone permission ONLY after user clicks Start
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        this.setMicPermissionStatus('unavailable');
        throw new Error(
          'Browser microphone API (navigator.mediaDevices.getUserMedia) is unavailable in this context.'
        );
      }

      this.setMicPermissionStatus('requesting');
      this.log('Requesting microphone permission via navigator.mediaDevices.getUserMedia...');

      try {
        this.mediaStream = await navigator.mediaDevices.getUserMedia({
          audio: {
            channelCount: 1,
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
        this.setMicPermissionStatus('granted');
        this.log('Microphone permission granted.');
      } catch (micErr) {
        const errName = micErr instanceof DOMException ? micErr.name : '';
        if (errName === 'NotAllowedError' || errName === 'PermissionDeniedError') {
          this.setMicPermissionStatus('denied');
          throw new Error(
            'Microphone permission denied. Allow microphone access in browser settings and retry.'
          );
        }
        if (errName === 'NotFoundError' || errName === 'DevicesNotFoundError') {
          this.setMicPermissionStatus('unavailable');
          throw new Error('No microphone input device found.');
        }
        this.setMicPermissionStatus('error');
        throw micErr;
      }

      if (this.isStopping) {
        await this.cleanupAudio();
        this.setAudioSessionStatus('stopped');
        this.setConnectionStatus('disconnected');
        return;
      }

      // 2. Connect WebSocket
      this.setConnectionStatus('connecting');
      this.log(`Opening WebSocket connection to ${wsUrl}...`);

      this.ws = new WebSocket(wsUrl);
      this.ws.binaryType = 'arraybuffer';

      await new Promise<void>((resolve, reject) => {
        if (!this.ws) return reject(new Error('WebSocket is null'));

        const onOpen = () => {
          cleanup();
          resolve();
        };

        const onError = () => {
          cleanup();
          reject(new Error(`Failed to connect to WebSocket gateway at ${wsUrl}`));
        };

        const cleanup = () => {
          this.ws?.removeEventListener('open', onOpen);
          this.ws?.removeEventListener('error', onError);
        };

        this.ws.addEventListener('open', onOpen);
        this.ws.addEventListener('error', onError);
      });

      if (this.isStopping) {
        await this.stopSession();
        return;
      }

      // 3. Perform versioned JSON protocol handshake BEFORE starting audio streaming
      this.setConnectionStatus('handshake');
      this.log('WebSocket connected. Sending session_start handshake...');

      const handshakePayload = {
        type: MSG_SESSION_START,
        protocol_version: AUDIO_PROTOCOL_VERSION,
        session_id: crypto.randomUUID(),
        sample_rate: AUDIO_SAMPLE_RATE,
        channels: AUDIO_CHANNELS,
        encoding: AUDIO_ENCODING,
        frame_duration_ms: AUDIO_FRAME_DURATION_MS,
      };

      this.ws.send(JSON.stringify(handshakePayload));

      await new Promise<void>((resolve, reject) => {
        if (!this.ws) return reject(new Error('WebSocket is null'));

        const onMessage = (event: MessageEvent) => {
          try {
            if (typeof event.data !== 'string') return;
            const data = JSON.parse(event.data);
            if (data.type === MSG_SESSION_READY) {
              cleanup();
              const vadEnabled = typeof data.vad_enabled === 'boolean' ? data.vad_enabled : true;
              const vadAgg = typeof data.vad_aggressiveness === 'number' ? data.vad_aggressiveness : 1;
              this.vadTracker.initialize(vadEnabled, vadAgg);
              this.log(
                `Received session_ready from server (session: ${data.session_id}, VAD=${vadEnabled ? `mode ${vadAgg}` : 'disabled'})`
              );
              resolve();
            } else if (data.type === MSG_ERROR) {
              cleanup();
              reject(new Error(`Server rejected handshake: ${data.message || data.error_code}`));
            }
          } catch {
            // Ignore malformed message during handshake wait
          }
        };

        const onClose = (event: CloseEvent) => {
          cleanup();
          reject(new Error(`WebSocket closed during handshake (code ${event.code})`));
        };

        const cleanup = () => {
          this.ws?.removeEventListener('message', onMessage);
          this.ws?.removeEventListener('close', onClose);
        };

        this.ws.addEventListener('message', onMessage);
        this.ws.addEventListener('close', onClose);
      });

      this.setConnectionStatus('connected');

      // 4. Initialize AudioContext + AudioWorklet (only after session_ready)
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      this.audioContext = new AudioCtx();
      if (this.audioContext.state === 'suspended') {
        await this.audioContext.resume();
      }
      this.hardwareSampleRate = this.audioContext.sampleRate;
      this.log(`AudioContext initialized (hardware sample rate: ${this.hardwareSampleRate} Hz)`);

      this.log('Loading AudioWorklet processor (/audio-processor.js)...');
      await this.audioContext.audioWorklet.addModule('/audio-processor.js');

      this.workletNode = new AudioWorkletNode(this.audioContext, 'audio-capture-processor');
      this.workletNode.port.postMessage({
        type: 'configure',
        targetSampleRate: AUDIO_SAMPLE_RATE,
        samplesPerFrame: AUDIO_SAMPLES_PER_FRAME,
        maxBufferedSamples: WORKLET_MAX_BUFFERED_SAMPLES,
      });

      this.sourceNode = this.audioContext.createMediaStreamSource(this.mediaStream);
      this.sourceNode.connect(this.workletNode);

      // Attach ongoing WebSocket listeners before enabling audio streaming
      this.ws.onmessage = (event: MessageEvent) => {
        try {
          if (typeof event.data === 'string') {
            const data = JSON.parse(event.data);
            if (data.type === MSG_ACK) {
              this.framesAcknowledged = data.frames_received;
              this.lastAckSequence = data.sequence_number;
              this.serverDurationMs = data.duration_ms;
              this.emitMetrics();
            } else if (data.type === MSG_SPEECH_STARTED || data.type === MSG_SPEECH_ENDED) {
              const vadEvent = parseVadServerEvent(data as Record<string, unknown>);
              if (vadEvent) {
                this.vadTracker.applyEvent(vadEvent);
                if (vadEvent.type === MSG_SPEECH_STARTED) {
                  this.log(`VAD: speech_started (seq #${vadEvent.sequence_number}, event #${vadEvent.event_index})`);
                } else {
                  this.log(
                    `VAD: speech_ended (seq #${vadEvent.sequence_number}, segment=${vadEvent.speech_duration_ms}ms, total=${vadEvent.total_speech_duration_ms}ms)`
                  );
                }
                this.emitMetrics();
              }
            } else if (data.type === MSG_SESSION_STOPPED) {
              this.log(
                `Server session_stopped: ${data.total_frames_received} frames, ${data.total_duration_ms} ms`
              );
              this.serverFramesReceived =
                typeof data.total_frames_received === 'number'
                  ? data.total_frames_received
                  : this.serverFramesReceived;
              this.serverDurationMs = data.total_duration_ms;
              this.emitMetrics();
            } else if (data.type === MSG_ERROR) {
              const msg = `${data.error_code}: ${data.message}`;
              this.log(`Server error: ${msg}`);
              this.callbacks.onError?.(msg);
              this.setAudioSessionStatus('error');
            }
          }
        } catch (err) {
          const errMsg = err instanceof Error ? err.message : 'Failed to parse incoming server message';
          this.log(`Server message error: ${errMsg}`);
          this.callbacks.onError?.(errMsg);
        }
      };

      this.ws.onclose = (event: CloseEvent) => {
        this.log(`WebSocket closed (code: ${event.code}, reason: ${event.reason || 'None'})`);
        this.isStreamingAllowed = false;
        this.stopDurationTimer();
        void this.cleanupAudio();
        this.vadTracker.markStopped();
        if (!this.isStopping && event.code !== 1000) {
          this.setConnectionStatus('error');
          this.setAudioSessionStatus('error');
          this.callbacks.onError?.(
            `WebSocket closed unexpectedly (code: ${event.code}${event.reason ? `, ${event.reason}` : ''})`
          );
        } else {
          this.setConnectionStatus('disconnected');
          if (this.audioSessionStatus !== 'error') {
            this.setAudioSessionStatus('stopped');
          }
        }
        this.emitMetrics();
      };

      this.ws.onerror = () => {
        this.log('WebSocket transport error encountered');
        this.callbacks.onError?.('WebSocket transport error occurred');
        this.setConnectionStatus('error');
        this.setAudioSessionStatus('error');
      };

      // Handle off-thread 320-sample Int16 PCM frames from AudioWorklet
      this.workletNode.port.onmessage = (
        event: MessageEvent<{
          type: string;
          pcmBuffer?: ArrayBuffer;
          rms?: number;
          droppedSamples?: number;
          isFinalFlushedFrame?: boolean;
        }>
      ) => {
        const payload = event.data;
        if (!payload || typeof payload !== 'object') return;

        if (payload.type === 'frame' && payload.pcmBuffer) {
          if (typeof payload.rms === 'number') {
            this.callbacks.onAudioLevel?.(payload.rms);
          }
          if (typeof payload.droppedSamples === 'number' && payload.droppedSamples > 0) {
            const droppedFrames = Math.ceil(payload.droppedSamples / AUDIO_SAMPLES_PER_FRAME);
            this.framesDropped += droppedFrames;
            this.log(`Worklet buffer overflow: dropped ${droppedFrames} frame(s)`);
            this.emitMetrics();
          }
          this.transmitPcmFrame(payload.pcmBuffer, Boolean(payload.isFinalFlushedFrame));
        } else if (payload.type === 'dropped' && typeof payload.droppedSamples === 'number') {
          const droppedFrames = Math.ceil(payload.droppedSamples / AUDIO_SAMPLES_PER_FRAME);
          this.framesDropped += droppedFrames;
          this.emitMetrics();
        }
      };

      this.isStreamingAllowed = true;
      this.startTime = Date.now();
      this.durationInterval = window.setInterval(() => {
        this.emitMetrics();
      }, 1000);

      this.setAudioSessionStatus('active');
      this.emitMetrics();
      this.log('Audio streaming session active. Transmitting 20 ms 16 kHz PCM frames...');
    } catch (error) {
      const errMsg = error instanceof Error ? error.message : String(error);
      this.log(`Failed to start audio session: ${errMsg}`);
      this.callbacks.onError?.(errMsg);
      this.isStreamingAllowed = false;
      this.stopDurationTimer();
      await this.cleanupAudio();
      if (this.ws) {
        try {
          if (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING) {
            this.ws.close(1000, 'Client startup aborted');
          }
        } catch {
          // Ignore close errors
        }
        this.ws = null;
      }
      this.vadTracker.markStopped();
      this.setConnectionStatus('error');
      this.setAudioSessionStatus('error');
      this.emitMetrics();
      throw error;
    }
  }

  private stopDurationTimer(): void {
    if (this.durationInterval !== null) {
      clearInterval(this.durationInterval);
      this.durationInterval = null;
    }
  }

  /**
   * Gracefully stop the audio session, releasing all microphone and WebSocket resources.
   * Safe to call in any state (including during component unmount or startup).
   */
  public async stopSession(): Promise<void> {
    if (
      this.audioSessionStatus === 'idle' ||
      this.audioSessionStatus === 'stopped' ||
      this.isStopping
    ) {
      return;
    }

    this.isStopping = true;
    this.setAudioSessionStatus('stopping');
    this.setConnectionStatus('stopping');
    this.log('Stopping audio session gracefully...');

    this.stopDurationTimer();

    // Flush any partial frame from worklet cleanly before halting outgoing frames
    if (this.workletNode) {
      await new Promise<void>((resolve) => {
        const timeout = window.setTimeout(resolve, 60);
        const prevHandler = this.workletNode?.port.onmessage;
        if (!this.workletNode) {
          clearTimeout(timeout);
          resolve();
          return;
        }
        this.workletNode.port.onmessage = (event) => {
          if (prevHandler && this.workletNode) {
            prevHandler.call(this.workletNode.port, event);
          }
          if (event.data?.type === 'stopped') {
            clearTimeout(timeout);
            resolve();
          }
        };
        try {
          this.workletNode.port.postMessage({ type: 'stop' });
        } catch {
          clearTimeout(timeout);
          resolve();
        }
      });
    }

    // Stop outgoing audio frames immediately
    this.isStreamingAllowed = false;

    // Release microphone hardware and audio nodes immediately
    await this.cleanupAudio();

    // Send session_stop and wait briefly for server summary before closing WebSocket
    if (this.ws) {
      const wsRef = this.ws;
      if (wsRef.readyState === WebSocket.OPEN) {
        await new Promise<void>((resolve) => {
          const timeout = window.setTimeout(resolve, 300);
          const onMsg = (event: MessageEvent) => {
            try {
              if (typeof event.data === 'string') {
                const parsed = JSON.parse(event.data);
                if (parsed.type === MSG_SESSION_STOPPED) {
                  clearTimeout(timeout);
                  wsRef.removeEventListener('message', onMsg);
                  resolve();
                }
              }
            } catch {
              // Ignore
            }
          };
          wsRef.addEventListener('message', onMsg);
          try {
            wsRef.send(JSON.stringify({ type: MSG_SESSION_STOP }));
            this.log('Sent session_stop control message to server');
          } catch {
            clearTimeout(timeout);
            wsRef.removeEventListener('message', onMsg);
            resolve();
          }
        });
      }

      if (wsRef.readyState === WebSocket.OPEN || wsRef.readyState === WebSocket.CONNECTING) {
        try {
          wsRef.close(1000, 'Client closed normally');
        } catch {
          // Ignore
        }
      }
      this.ws = null;
    }

    this.transmitter.reset(0);
    this.vadTracker.markStopped();
    this.setConnectionStatus('disconnected');
    this.setAudioSessionStatus('stopped');
    this.callbacks.onAudioLevel?.(0);
    this.emitMetrics();
    this.log('Audio session stopped cleanly. Microphone hardware released.');
  }

  /**
   * Clean up AudioContext, MediaStream tracks, and AudioWorkletNode.
   */
  private async cleanupAudio(): Promise<void> {
    if (this.workletNode) {
      try {
        this.workletNode.port.postMessage({ type: 'stop' });
      } catch {
        // Ignore if port already closed
      }
      this.workletNode.disconnect();
      this.workletNode.port.onmessage = null;
      this.workletNode = null;
    }

    if (this.sourceNode) {
      this.sourceNode.disconnect();
      this.sourceNode = null;
    }

    if (this.mediaStream) {
      this.mediaStream.getTracks().forEach((track) => {
        track.stop();
        this.log(`Microphone track ${track.label || track.id} stopped`);
      });
      this.mediaStream = null;
    }

    if (this.audioContext && this.audioContext.state !== 'closed') {
      try {
        await this.audioContext.close();
        this.log('AudioContext closed');
      } catch {
        // Ignore AudioContext close errors
      }
      this.audioContext = null;
    }

    this.callbacks.onAudioLevel?.(0);
  }
}
