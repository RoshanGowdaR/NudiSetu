import React, { useEffect, useRef, useState } from 'react';
import './App.css';
import {
  AudioSessionStatus,
  AudioStreamingClient,
  ConnectionStatus,
  MicPermissionStatus,
  TransportMetrics,
} from './audio/client';
import {
  AUDIO_CHANNELS,
  AUDIO_ENCODING,
  AUDIO_FRAME_DURATION_MS,
  AUDIO_HEADER_BYTES,
  AUDIO_PAYLOAD_BYTES,
  AUDIO_PROTOCOL_VERSION,
  AUDIO_SAMPLES_PER_FRAME,
  AUDIO_SAMPLE_RATE,
  AUDIO_TOTAL_FRAME_BYTES,
  DEFAULT_WS_URL,
} from './audio/constants';
import {
  appendBoundedLog,
  DEFAULT_MAX_LOG_ENTRIES,
  LogScrollController,
  LogScrollUiState,
} from './audio/logScroll';

export const App: React.FC = () => {
  const [connectionStatus, setConnectionStatus] =
    useState<ConnectionStatus>('disconnected');
  const [micPermission, setMicPermission] =
    useState<MicPermissionStatus>('prompt');
  const [audioSessionStatus, setAudioSessionStatus] =
    useState<AudioSessionStatus>('idle');
  const [audioLevel, setAudioLevel] = useState<number>(0);
  const [metrics, setMetrics] = useState<TransportMetrics>({
    framesSent: 0,
    framesAcknowledged: 0,
    serverFramesReceived: null,
    bytesSent: 0,
    framesDropped: 0,
    lastAckSequence: null,
    serverDurationMs: 0,
    clientDurationSeconds: 0,
    sampleRate: AUDIO_SAMPLE_RATE,
    hardwareSampleRate: 0,
    encoding: AUDIO_ENCODING,
    vadEnabled: true,
    vadAggressiveness: null,
    vadState: 'idle',
    speechSegmentsCount: 0,
    totalSpeechDurationMs: 0,
    lastVadEventSeq: null,
  });
  const [wsUrl, setWsUrl] = useState<string>(DEFAULT_WS_URL);
  const [logs, setLogs] = useState<string[]>([]);
  const [logScrollState, setLogScrollState] = useState<LogScrollUiState>({
    isAutoFollowPaused: false,
    hasUnseenMessages: false,
  });
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const clientRef = useRef<AudioStreamingClient | null>(null);
  const logContainerRef = useRef<HTMLDivElement | null>(null);
  const scrollControllerRef = useRef<LogScrollController | null>(null);

  useEffect(() => {
    const controller = new LogScrollController({
      onUiStateChange: (nextState) => {
        setLogScrollState(nextState);
      },
    });
    scrollControllerRef.current = controller;

    clientRef.current = new AudioStreamingClient({
      onConnectionStatusChange: (newStatus) => {
        setConnectionStatus(newStatus);
      },
      onMicPermissionChange: (perm) => {
        setMicPermission(perm);
      },
      onAudioSessionStatusChange: (sessStatus) => {
        setAudioSessionStatus(sessStatus);
        if (sessStatus === 'active') {
          setErrorMessage(null);
        }
      },
      onMetrics: (newMetrics) => {
        setMetrics(newMetrics);
      },
      onAudioLevel: (level) => {
        setAudioLevel(level);
      },
      onError: (err) => {
        setErrorMessage(err);
      },
      onLog: (msg) => {
        setLogs((prev) => appendBoundedLog(prev, msg, DEFAULT_MAX_LOG_ENTRIES));
      },
    });

    return () => {
      controller.dispose();
      scrollControllerRef.current = null;
      void clientRef.current?.stopSession();
    };
  }, []);

  useEffect(() => {
    if (logs.length === 0) return;
    scrollControllerRef.current?.onLogsUpdated(() => logContainerRef.current);
  }, [logs]);

  const handleLogScroll = () => {
    if (logContainerRef.current) {
      scrollControllerRef.current?.handleScroll(logContainerRef.current);
    }
  };

  const handleJumpToLatest = () => {
    scrollControllerRef.current?.jumpToLatest(logContainerRef.current);
  };

  const handleClearLogs = () => {
    setLogs([]);
    scrollControllerRef.current?.reset();
  };

  const handleStart = async () => {
    setErrorMessage(null);
    try {
      await clientRef.current?.startSession(wsUrl);
    } catch {
      // Error surfaced cleanly via onError callback
    }
  };

  const handleStop = async () => {
    await clientRef.current?.stopSession();
  };

  const formatBytes = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  const formatTimer = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  const isBusy =
    audioSessionStatus === 'starting' ||
    audioSessionStatus === 'active' ||
    audioSessionStatus === 'stopping';

  const getConnectionBadge = () => {
    switch (connectionStatus) {
      case 'connected':
        return <span className="badge badge-success">● Connected</span>;
      case 'connecting':
        return <span className="badge badge-warning">◌ Connecting</span>;
      case 'handshake':
        return <span className="badge badge-warning">◌ Handshake</span>;
      case 'stopping':
        return <span className="badge badge-warning">◌ Closing</span>;
      case 'error':
        return <span className="badge badge-danger">✕ Error</span>;
      default:
        return <span className="badge badge-secondary">○ Disconnected</span>;
    }
  };

  const getMicBadge = () => {
    switch (micPermission) {
      case 'granted':
        return <span className="badge badge-success">● Granted</span>;
      case 'requesting':
        return <span className="badge badge-warning">◌ Requesting</span>;
      case 'denied':
        return <span className="badge badge-danger">✕ Denied</span>;
      case 'unavailable':
      case 'error':
        return <span className="badge badge-danger">✕ Unavailable</span>;
      default:
        return <span className="badge badge-secondary">○ Prompt on Start</span>;
    }
  };

  const getSessionBadge = () => {
    switch (audioSessionStatus) {
      case 'active':
        return <span className="badge badge-success">● Streaming</span>;
      case 'starting':
        return <span className="badge badge-warning">◌ Starting</span>;
      case 'stopping':
        return <span className="badge badge-warning">◌ Stopping</span>;
      case 'stopped':
        return <span className="badge badge-info">■ Stopped</span>;
      case 'error':
        return <span className="badge badge-danger">✕ Error</span>;
      default:
        return <span className="badge badge-secondary">○ Idle</span>;
    }
  };

  const getVadBadge = () => {
    if (!metrics.vadEnabled) {
      return <span className="badge badge-secondary">Disabled</span>;
    }
    switch (metrics.vadState) {
      case 'speech_detected':
        return <span className="badge badge-success">● Speech Detected</span>;
      case 'speech_ended':
        return <span className="badge badge-info">◌ Speech Ended</span>;
      case 'silence':
        return <span className="badge badge-warning">○ Listening / Silence</span>;
      default:
        return <span className="badge badge-secondary">○ Idle</span>;
    }
  };

  return (
    <div className="simulator-container">
      {/* Header */}
      <header className="header">
        <div className="header-brand">
          <div className="logo-icon">🎙️</div>
          <div>
            <h1 className="title">
              NudiSetu Voice Simulator{' '}
              <span className="vernacular-title">| ನುಡಿಸೇತು ಧ್ವನಿ ಸಿಮ್ಯುಲೇಟರ್</span>
            </h1>
            <p className="subtitle">
              Real-Time Browser Microphone → WebSocket → FastAPI Gateway + WebRTC VAD (Day 6)
            </p>
          </div>
        </div>
        <div className="axiom-tag">
          <span className="axiom-label">ARCHITECTURAL RULE:</span>
          <strong> CODE DECIDES. LLM SPEAKS.</strong>
        </div>
      </header>

      {/* Main Grid */}
      <div className="grid-layout">
        {/* Left Column: Status, Controls & Visualizer */}
        <div className="column">
          {/* Status & Control Panel */}
          <div className="card">
            <div className="card-header">
              <h2>Session Transport Controls</h2>
              <span className="timer-badge">⏱ {formatTimer(metrics.clientDurationSeconds)}</span>
            </div>

            <div className="status-row-grid">
              <div className="status-pill-box">
                <span className="status-pill-label">Connection Status</span>
                {getConnectionBadge()}
              </div>
              <div className="status-pill-box">
                <span className="status-pill-label">Microphone Permission</span>
                {getMicBadge()}
              </div>
              <div className="status-pill-box">
                <span className="status-pill-label">Audio Session Status</span>
                {getSessionBadge()}
              </div>
            </div>

            <div className="control-group">
              <label htmlFor="ws-endpoint" className="input-label">
                WebSocket Audio Gateway Endpoint:
              </label>
              <input
                id="ws-endpoint"
                type="text"
                className="text-input"
                value={wsUrl}
                disabled={isBusy}
                onChange={(e) => setWsUrl(e.target.value)}
              />
            </div>

            <div className="button-group">
              <button
                className="btn btn-primary"
                onClick={handleStart}
                disabled={isBusy}
              >
                ▶ Start Session
              </button>
              <button
                className="btn btn-danger"
                onClick={handleStop}
                disabled={audioSessionStatus !== 'active' && audioSessionStatus !== 'starting'}
              >
                ⏹ Stop Session
              </button>
            </div>

            {errorMessage && (
              <div className="alert alert-error" role="alert">
                <strong>Error:</strong> {errorMessage}
              </div>
            )}
          </div>

          {/* Live Audio Level Meter */}
          <div className="card">
            <div className="card-header">
              <h2>Input Volume Indicator</h2>
              <span className="mono-text">
                RMS: {(audioLevel * 100).toFixed(1)}%
              </span>
            </div>
            <div className="vu-meter-bg">
              <div
                className="vu-meter-bar"
                style={{
                  width: `${Math.min(100, Math.round(audioLevel * 150))}%`,
                  backgroundColor:
                    audioLevel > 0.7 ? '#ef4444' : audioLevel > 0.4 ? '#f59e0b' : '#10b981',
                }}
              />
            </div>
            <div className="meter-labels">
              <span>0%</span>
              <span>Silence</span>
              <span>Speaking Range</span>
              <span>100%</span>
            </div>
          </div>

          {/* Format Specification */}
          <div className="card">
            <div className="card-header">
              <h2>Canonical Audio Format Specification</h2>
              <span className="badge badge-info">v{AUDIO_PROTOCOL_VERSION}</span>
            </div>
            <div className="spec-table">
              <div className="spec-row">
                <span className="spec-key">Audio Encoding</span>
                <span className="spec-val mono-text">{metrics.encoding} (Signed 16-bit LE)</span>
              </div>
              <div className="spec-row">
                <span className="spec-key">Channels</span>
                <span className="spec-val mono-text">{AUDIO_CHANNELS} (Mono)</span>
              </div>
              <div className="spec-row">
                <span className="spec-key">Target Sample Rate</span>
                <span className="spec-val mono-text">{metrics.sampleRate.toLocaleString()} Hz</span>
              </div>
              <div className="spec-row">
                <span className="spec-key">Hardware Sample Rate</span>
                <span className="spec-val mono-text">
                  {metrics.hardwareSampleRate > 0
                    ? `${metrics.hardwareSampleRate.toLocaleString()} Hz (Band-limited → 16 kHz)`
                    : 'Auto-detected on Start'}
                </span>
              </div>
              <div className="spec-row">
                <span className="spec-key">Frame Duration</span>
                <span className="spec-val mono-text">{AUDIO_FRAME_DURATION_MS} ms</span>
              </div>
              <div className="spec-row">
                <span className="spec-key">Samples per Frame</span>
                <span className="spec-val mono-text">{AUDIO_SAMPLES_PER_FRAME} samples</span>
              </div>
              <div className="spec-row">
                <span className="spec-key">Binary Frame Layout</span>
                <span className="spec-val mono-text">
                  {AUDIO_TOTAL_FRAME_BYTES} B ({AUDIO_HEADER_BYTES} B Header + {AUDIO_PAYLOAD_BYTES} B PCM)
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: Telemetry Metrics & Event Logs */}
        <div className="column">
          {/* Live Telemetry Card */}
          <div className="card">
            <div className="card-header">
              <h2>Live Transport Telemetry</h2>
              <span className="mono-text">
                {metrics.serverFramesReceived !== null
                  ? `Total Received: ${metrics.serverFramesReceived} frames`
                  : metrics.lastAckSequence !== null
                    ? `Last Ack Seq #${metrics.lastAckSequence}`
                    : 'Awaiting frames'}
              </span>
            </div>
            <div className="metrics-grid">
              <div className="metric-box">
                <span className="metric-label">Frames Sent</span>
                <span className="metric-value">{metrics.framesSent}</span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Frames Acknowledged</span>
                <span className="metric-value">{metrics.framesAcknowledged}</span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Total Bytes Transmitted</span>
                <span className="metric-value">{formatBytes(metrics.bytesSent)}</span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Frames Dropped (Backpressure)</span>
                <span
                  className={`metric-value ${
                    metrics.framesDropped > 0 ? 'metric-warn' : ''
                  }`}
                >
                  {metrics.framesDropped}
                </span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Session Duration (Client)</span>
                <span className="metric-value">{formatTimer(metrics.clientDurationSeconds)}</span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Server Ack Duration</span>
                <span className="metric-value">
                  {metrics.serverDurationMs > 0
                    ? `${(metrics.serverDurationMs / 1000).toFixed(2)} s`
                    : '0.00 s'}
                </span>
              </div>
            </div>
          </div>

          {/* Voice Activity Detection (WebRTC VAD) Card */}
          <div className="card">
            <div className="card-header">
              <h2>Voice Activity Detection (WebRTC VAD)</h2>
              <div>{getVadBadge()}</div>
            </div>
            <div className="metrics-grid">
              <div className="metric-box">
                <span className="metric-label">Speech Segments Detected</span>
                <span className="metric-value">{metrics.speechSegmentsCount}</span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Total Speech-Active Duration</span>
                <span className="metric-value">
                  {(metrics.totalSpeechDurationMs / 1000).toFixed(2)} s
                </span>
              </div>
              <div className="metric-box">
                <span className="metric-label">VAD Aggressiveness Mode</span>
                <span className="metric-value">
                  {metrics.vadEnabled
                    ? metrics.vadAggressiveness !== null
                      ? `Mode ${metrics.vadAggressiveness}`
                      : 'Mode 1'
                    : 'Off'}
                </span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Last VAD Event Seq</span>
                <span className="metric-value">
                  {metrics.lastVadEventSeq !== null ? `#${metrics.lastVadEventSeq}` : '—'}
                </span>
              </div>
            </div>
            <div className="pipeline-stage-note">
              <span>
                <strong>Audio Received:</strong>{' '}
                {metrics.serverFramesReceived !== null
                  ? `${metrics.serverFramesReceived} frames (server stopped)`
                  : `${metrics.framesAcknowledged} frames acked`}
              </span>
              <span>•</span>
              <span><strong>Speech Detected:</strong> {metrics.speechSegmentsCount} segment(s)</span>
              <span>•</span>
              <span><strong>Speech Transcribed:</strong> Not enabled (Day 6)</span>
            </div>
          </div>

          {/* Real-time Protocol Console Logs */}
          <div className="card flex-grow">
            <div className="card-header">
              <div className="log-title-group">
                <h2>Errors &amp; Connection Messages</h2>
                {logScrollState.isAutoFollowPaused && (
                  <span className="log-paused-pill">Auto-follow paused</span>
                )}
              </div>
              <div className="log-header-actions">
                {logScrollState.isAutoFollowPaused && (
                  <button
                    type="button"
                    className="btn-small btn-jump-latest"
                    onClick={handleJumpToLatest}
                  >
                    {logScrollState.hasUnseenMessages ? '↓ New messages' : '↓ Jump to latest'}
                  </button>
                )}
                <button type="button" className="btn-small" onClick={handleClearLogs}>
                  Clear
                </button>
              </div>
            </div>
            <div
              ref={logContainerRef}
              className="console-terminal"
              onScroll={handleLogScroll}
            >
              {logs.length === 0 ? (
                <div className="terminal-placeholder">
                  Ready. Click &quot;Start Session&quot; to grant microphone access and stream audio frames...
                </div>
              ) : (
                logs.map((logItem, index) => (
                  <div key={index} className="terminal-line">
                    {logItem}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default App;
