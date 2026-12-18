/**
 * AudioWorkletProcessor for NudiSetu real-time microphone capture.
 * Performs off-main-thread mono downmixing, band-limited Blackman-windowed Sinc
 * resampling to 16 kHz, PCM S16LE conversion, bounded buffering, and fixed 320-sample
 * frame assembly transferred via Transferable ArrayBuffers.
 */

const TARGET_SAMPLE_RATE = 16000;
const SAMPLES_PER_FRAME = 320;
const MAX_BUFFERED_SAMPLES = 3200; // 200 ms cap at 16 kHz
const SINC_HALF_WIDTH = 12;

function sinc(x) {
  if (Math.abs(x) < 1e-8) return 1.0;
  const px = Math.PI * x;
  return Math.sin(px) / px;
}

function blackmanWindow(u) {
  return 0.42 - 0.5 * Math.cos(2 * Math.PI * u) + 0.08 * Math.cos(4 * Math.PI * u);
}

class AudioCaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.sourceSampleRate = typeof sampleRate === 'number' && sampleRate > 0 ? sampleRate : 48000;
    this.targetSampleRate = TARGET_SAMPLE_RATE;
    this.samplesPerFrame = SAMPLES_PER_FRAME;
    this.maxBufferedSamples = MAX_BUFFERED_SAMPLES;
    this.stopped = false;

    this.ratio = this.sourceSampleRate / this.targetSampleRate;
    this.cutoffRatio = this.ratio > 1.0 ? 0.9 / this.ratio : 1.0;
    this.halfWidth = Math.max(SINC_HALF_WIDTH, Math.ceil(SINC_HALF_WIDTH * this.ratio));

    this.resampleHistory = new Float32Array(0);
    this.nextSourcePos = 0;

    // Bounded Int16 ring/sample queue
    this.pcmQueue = new Int16Array(this.maxBufferedSamples);
    this.pcmLength = 0;

    this.port.onmessage = (event) => {
      const msg = event.data;
      if (!msg || typeof msg !== 'object') return;

      if (msg.type === 'configure') {
        if (typeof msg.targetSampleRate === 'number' && msg.targetSampleRate > 0) {
          this.targetSampleRate = msg.targetSampleRate;
          this.ratio = this.sourceSampleRate / this.targetSampleRate;
          this.cutoffRatio = this.ratio > 1.0 ? 0.9 / this.ratio : 1.0;
          this.halfWidth = Math.max(SINC_HALF_WIDTH, Math.ceil(SINC_HALF_WIDTH * this.ratio));
        }
        if (typeof msg.samplesPerFrame === 'number' && msg.samplesPerFrame > 0) {
          this.samplesPerFrame = msg.samplesPerFrame;
        }
        if (typeof msg.maxBufferedSamples === 'number' && msg.maxBufferedSamples >= this.samplesPerFrame) {
          this.maxBufferedSamples = msg.maxBufferedSamples;
          this.pcmQueue = new Int16Array(this.maxBufferedSamples);
          this.pcmLength = 0;
        }
      } else if (msg.type === 'stop') {
        this.flushPartialAndStop();
      }
    };
  }

  mixInputToMono(inputChannels) {
    const numChannels = inputChannels.length;
    const blockLen = inputChannels[0].length;
    if (numChannels === 1) {
      return inputChannels[0];
    }
    const mono = new Float32Array(blockLen);
    const scale = 1.0 / numChannels;
    for (let i = 0; i < blockLen; i++) {
      let sum = 0;
      for (let ch = 0; ch < numChannels; ch++) {
        sum += inputChannels[ch][i] || 0;
      }
      mono[i] = sum * scale;
    }
    return mono;
  }

  calculateRMS(mono) {
    if (mono.length === 0) return 0;
    let sumSq = 0;
    for (let i = 0; i < mono.length; i++) {
      sumSq += mono[i] * mono[i];
    }
    return Math.min(1.0, Math.sqrt(sumSq / mono.length));
  }

  resampleBlock(mono) {
    if (this.sourceSampleRate === this.targetSampleRate) {
      return mono;
    }

    const combined = new Float32Array(this.resampleHistory.length + mono.length);
    combined.set(this.resampleHistory, 0);
    combined.set(mono, this.resampleHistory.length);

    const maxCenter = combined.length - 1 - this.halfWidth;
    if (this.nextSourcePos > maxCenter) {
      const maxHistory = this.halfWidth * 4;
      if (combined.length > maxHistory) {
        const trim = combined.length - maxHistory;
        this.resampleHistory = combined.slice(trim);
        this.nextSourcePos = Math.max(0, this.nextSourcePos - trim);
      } else {
        this.resampleHistory = combined;
      }
      return new Float32Array(0);
    }

    const estCount = Math.floor((maxCenter - this.nextSourcePos) / this.ratio) + 1;
    const out = new Float32Array(Math.max(0, estCount));
    let outIdx = 0;

    while (this.nextSourcePos <= maxCenter && outIdx < out.length) {
      const center = this.nextSourcePos;
      const start = Math.max(0, Math.floor(center) - this.halfWidth);
      const end = Math.min(combined.length - 1, Math.ceil(center) + this.halfWidth);

      let acc = 0.0;
      let weightSum = 0.0;
      for (let j = start; j <= end; j++) {
        const delta = j - center;
        const u = (delta + this.halfWidth) / (2 * this.halfWidth);
        if (u < 0 || u > 1) continue;
        const w = sinc(delta * this.cutoffRatio) * blackmanWindow(u);
        acc += combined[j] * w;
        weightSum += w;
      }
      out[outIdx++] = weightSum > 1e-8 ? acc / weightSum : 0.0;
      this.nextSourcePos += this.ratio;
    }

    const keepFrom = Math.max(0, Math.floor(this.nextSourcePos) - this.halfWidth);
    this.resampleHistory = combined.slice(keepFrom);
    this.nextSourcePos -= keepFrom;

    return outIdx === out.length ? out : out.slice(0, outIdx);
  }

  enqueuePcmSamples(floatSamples) {
    let droppedSamples = 0;
    for (let i = 0; i < floatSamples.length; i++) {
      const s = Math.max(-1.0, Math.min(1.0, floatSamples[i]));
      const intSample = s < 0 ? Math.round(s * 32768) : Math.round(s * 32767);

      if (this.pcmLength >= this.maxBufferedSamples) {
        // Bounded safety cap: shift left by 1 frame (or 1 sample) to drop oldest overflow
        const dropCount = Math.min(this.samplesPerFrame, this.pcmLength);
        this.pcmQueue.copyWithin(0, dropCount, this.pcmLength);
        this.pcmLength -= dropCount;
        droppedSamples += dropCount;
      }
      this.pcmQueue[this.pcmLength++] = intSample;
    }
    return droppedSamples;
  }

  emitReadyFrames(rms, droppedSamples) {
    let sentAny = false;
    while (this.pcmLength >= this.samplesPerFrame) {
      const frame = new Int16Array(this.samplesPerFrame);
      frame.set(this.pcmQueue.subarray(0, this.samplesPerFrame));

      const remaining = this.pcmLength - this.samplesPerFrame;
      if (remaining > 0) {
        this.pcmQueue.copyWithin(0, this.samplesPerFrame, this.pcmLength);
      }
      this.pcmLength = remaining;

      this.port.postMessage(
        {
          type: 'frame',
          pcmBuffer: frame.buffer,
          rms,
          droppedSamples: sentAny ? 0 : droppedSamples,
        },
        [frame.buffer]
      );
      sentAny = true;
    }
    return sentAny;
  }

  flushPartialAndStop() {
    if (this.stopped) return;
    this.stopped = true;

    if (this.pcmLength > 0) {
      // Zero-pad final incomplete frame to preserve canonical 320-sample frame contract
      const finalFrame = new Int16Array(this.samplesPerFrame);
      const count = Math.min(this.pcmLength, this.samplesPerFrame);
      finalFrame.set(this.pcmQueue.subarray(0, count));
      this.pcmLength = 0;

      this.port.postMessage(
        {
          type: 'frame',
          pcmBuffer: finalFrame.buffer,
          rms: 0,
          droppedSamples: 0,
          isFinalFlushedFrame: true,
        },
        [finalFrame.buffer]
      );
    }

    this.resampleHistory = new Float32Array(0);
    this.pcmLength = 0;
    this.port.postMessage({ type: 'stopped' });
  }

  process(inputs) {
    if (this.stopped) {
      return false;
    }

    const input = inputs[0];
    if (!input || input.length === 0 || !input[0] || input[0].length === 0) {
      return true;
    }

    const mono = this.mixInputToMono(input);
    const rms = this.calculateRMS(mono);
    const resampled = this.resampleBlock(mono);
    const droppedSamples = this.enqueuePcmSamples(resampled);
    const emitted = this.emitReadyFrames(rms, droppedSamples);

    if (!emitted && droppedSamples > 0) {
      this.port.postMessage({ type: 'dropped', droppedSamples });
    }

    return true;
  }
}

registerProcessor('audio-capture-processor', AudioCaptureProcessor);
