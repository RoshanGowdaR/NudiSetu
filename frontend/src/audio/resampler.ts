/**
 * Band-limited audio resampling, mono downmixing, and linear PCM conversion utilities for NudiSetu.
 * Converts arbitrary browser input sample rates (e.g., 44.1 kHz, 48 kHz) to 16 kHz mono Int16 PCM
 * using a Blackman-windowed Sinc low-pass filter to prevent aliasing distortion.
 */

import { AUDIO_SAMPLE_RATE } from './constants';

const DEFAULT_SINC_HALF_WIDTH = 12;

/**
 * Downmixes multi-channel Float32 planar audio into a single mono Float32Array.
 */
export function mixToMono(channels: readonly Float32Array[]): Float32Array {
  if (channels.length === 0) {
    return new Float32Array(0);
  }
  const length = channels[0].length;
  if (channels.length === 1) {
    const copy = new Float32Array(length);
    copy.set(channels[0]);
    return copy;
  }

  const mono = new Float32Array(length);
  const scale = 1.0 / channels.length;
  for (let i = 0; i < length; i++) {
    let sum = 0;
    for (let ch = 0; ch < channels.length; ch++) {
      sum += channels[ch][i] ?? 0;
    }
    mono[i] = sum * scale;
  }
  return mono;
}

/**
 * Blackman window function evaluated at normalized position u in [0, 1].
 */
function blackmanWindow(u: number): number {
  return 0.42 - 0.5 * Math.cos(2 * Math.PI * u) + 0.08 * Math.cos(4 * Math.PI * u);
}

/**
 * Normalized sinc(x) = sin(pi * x) / (pi * x).
 */
function sinc(x: number): number {
  if (Math.abs(x) < 1e-8) return 1.0;
  const px = Math.PI * x;
  return Math.sin(px) / px;
}

/**
 * Resamples a Float32Array from an arbitrary source sample rate to the target sample rate (default 16000 Hz)
 * using a band-limited Blackman-windowed Sinc low-pass filter.
 */
export function resampleFloat32(
  input: Float32Array,
  sourceSampleRate: number,
  targetSampleRate: number = AUDIO_SAMPLE_RATE
): Float32Array {
  if (sourceSampleRate <= 0 || targetSampleRate <= 0) {
    throw new Error('Sample rates must be strictly positive');
  }

  if (input.length === 0) {
    return new Float32Array(0);
  }

  if (sourceSampleRate === targetSampleRate) {
    const copy = new Float32Array(input.length);
    copy.set(input);
    return copy;
  }

  const ratio = sourceSampleRate / targetSampleRate;
  const outputLength = Math.max(1, Math.round(input.length / ratio));
  const output = new Float32Array(outputLength);

  // Cutoff below Nyquist of the target rate when downsampling to prevent aliasing
  const cutoffRatio = ratio > 1.0 ? 0.9 / ratio : 1.0;
  const halfWidth = Math.max(DEFAULT_SINC_HALF_WIDTH, Math.ceil(DEFAULT_SINC_HALF_WIDTH * ratio));

  for (let i = 0; i < outputLength; i++) {
    const center = i * ratio;
    const start = Math.max(0, Math.floor(center) - halfWidth);
    const end = Math.min(input.length - 1, Math.ceil(center) + halfWidth);

    let acc = 0.0;
    let weightSum = 0.0;

    for (let j = start; j <= end; j++) {
      const delta = j - center;
      const u = (delta + halfWidth) / (2 * halfWidth);
      if (u < 0 || u > 1) continue;

      const w = sinc(delta * cutoffRatio) * blackmanWindow(u);
      acc += input[j] * w;
      weightSum += w;
    }

    output[i] = weightSum > 1e-8 ? acc / weightSum : 0.0;
  }

  return output;
}

/**
 * Stateful block-by-block band-limited resampler preserving phase and filter overlap
 * across variable-size AudioWorklet input blocks without boundary clicks.
 */
export class StreamingResampler {
  private readonly sourceSampleRate: number;
  private readonly targetSampleRate: number;
  private readonly ratio: number;
  private readonly cutoffRatio: number;
  private readonly halfWidth: number;
  private history: Float32Array = new Float32Array(0);
  private nextSourcePos: number = 0;

  constructor(sourceSampleRate: number, targetSampleRate: number = AUDIO_SAMPLE_RATE) {
    if (sourceSampleRate <= 0 || targetSampleRate <= 0) {
      throw new Error('Sample rates must be strictly positive');
    }
    this.sourceSampleRate = sourceSampleRate;
    this.targetSampleRate = targetSampleRate;
    this.ratio = sourceSampleRate / targetSampleRate;
    this.cutoffRatio = this.ratio > 1.0 ? 0.9 / this.ratio : 1.0;
    this.halfWidth = Math.max(
      DEFAULT_SINC_HALF_WIDTH,
      Math.ceil(DEFAULT_SINC_HALF_WIDTH * this.ratio)
    );
  }

  public reset(): void {
    this.history = new Float32Array(0);
    this.nextSourcePos = 0;
  }

  public process(block: Float32Array): Float32Array {
    if (block.length === 0) {
      return new Float32Array(0);
    }

    if (this.sourceSampleRate === this.targetSampleRate) {
      const copy = new Float32Array(block.length);
      copy.set(block);
      return copy;
    }

    const combined = new Float32Array(this.history.length + block.length);
    combined.set(this.history, 0);
    combined.set(block, this.history.length);

    const maxCenter = combined.length - 1 - this.halfWidth;
    if (this.nextSourcePos > maxCenter) {
      // Not enough future lookahead samples yet; retain bounded history
      const maxHistory = this.halfWidth * 4;
      if (combined.length > maxHistory) {
        const trim = combined.length - maxHistory;
        this.history = combined.slice(trim);
        this.nextSourcePos = Math.max(0, this.nextSourcePos - trim);
      } else {
        this.history = combined;
      }
      return new Float32Array(0);
    }

    const estimatedCount = Math.floor((maxCenter - this.nextSourcePos) / this.ratio) + 1;
    const output = new Float32Array(Math.max(0, estimatedCount));
    let outIdx = 0;

    while (this.nextSourcePos <= maxCenter && outIdx < output.length) {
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
      output[outIdx++] = weightSum > 1e-8 ? acc / weightSum : 0.0;
      this.nextSourcePos += this.ratio;
    }

    // Retain only the overlap tail needed for the next block
    const keepFrom = Math.max(0, Math.floor(this.nextSourcePos) - this.halfWidth);
    this.history = combined.slice(keepFrom);
    this.nextSourcePos -= keepFrom;

    return outIdx === output.length ? output : output.slice(0, outIdx);
  }
}

/**
 * Converts normalized Float32 audio samples [-1.0, 1.0] to signed 16-bit integers [-32768, 32767].
 * Clamps out-of-range values to prevent integer overflow clipping distortion.
 */
export function floatTo16BitPCM(input: Float32Array): Int16Array {
  const output = new Int16Array(input.length);
  for (let i = 0; i < input.length; i++) {
    const s = Math.max(-1.0, Math.min(1.0, input[i]));
    output[i] = s < 0 ? Math.round(s * 32768) : Math.round(s * 32767);
  }
  return output;
}

/**
 * Computes root-mean-square (RMS) signal level normalized between 0.0 and 1.0.
 */
export function calculateRMS(input: Float32Array | Int16Array): number {
  if (input.length === 0) return 0.0;

  let sumSquares = 0;
  if (input instanceof Float32Array) {
    for (let i = 0; i < input.length; i++) {
      sumSquares += input[i] * input[i];
    }
    return Math.min(1.0, Math.sqrt(sumSquares / input.length));
  } else {
    for (let i = 0; i < input.length; i++) {
      const norm = input[i] / 32768.0;
      sumSquares += norm * norm;
    }
    return Math.min(1.0, Math.sqrt(sumSquares / input.length));
  }
}
