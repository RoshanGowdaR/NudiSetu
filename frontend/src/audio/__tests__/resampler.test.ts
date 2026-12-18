import { describe, expect, it } from 'vitest';
import {
  calculateRMS,
  floatTo16BitPCM,
  mixToMono,
  resampleFloat32,
  StreamingResampler,
} from '../resampler';

describe('Audio Resampler, Mono Downmixer, and PCM Converter', () => {
  it('downmixes stereo channels to mono accurately', () => {
    const left = new Float32Array([1.0, 0.5, -0.5, 0.0]);
    const right = new Float32Array([0.0, 0.5, -0.5, -1.0]);
    const mono = mixToMono([left, right]);

    expect(mono.length).toBe(4);
    expect(mono[0]).toBeCloseTo(0.5, 5);
    expect(mono[1]).toBeCloseTo(0.5, 5);
    expect(mono[2]).toBeCloseTo(-0.5, 5);
    expect(mono[3]).toBeCloseTo(-0.5, 5);
  });

  it('resamples 48 kHz to 16 kHz at exact 3:1 ratio', () => {
    const input = new Float32Array(4800);
    for (let i = 0; i < input.length; i++) {
      input[i] = Math.sin((2 * Math.PI * 440 * i) / 48000);
    }

    const resampled = resampleFloat32(input, 48000, 16000);
    expect(resampled.length).toBe(1600);
    expect(resampled).toBeInstanceOf(Float32Array);
  });

  it('attenuates above-Nyquist frequencies during band-limited downsampling (anti-aliasing)', () => {
    // 18 kHz tone at 48 kHz is above 16 kHz Nyquist (8 kHz) and must be attenuated
    const highFreq = new Float32Array(4800);
    const passBand = new Float32Array(4800);
    for (let i = 0; i < 4800; i++) {
      highFreq[i] = Math.sin((2 * Math.PI * 18000 * i) / 48000);
      passBand[i] = Math.sin((2 * Math.PI * 1000 * i) / 48000);
    }

    const resampledHigh = resampleFloat32(highFreq, 48000, 16000);
    const resampledPass = resampleFloat32(passBand, 48000, 16000);

    // Exclude edge transient samples when measuring steady-state attenuation
    const highRms = calculateRMS(resampledHigh.subarray(100, 1500));
    const passRms = calculateRMS(resampledPass.subarray(100, 1500));

    expect(passRms).toBeGreaterThan(0.65);
    expect(highRms).toBeLessThan(0.05);
  });

  it('resamples 44.1 kHz to 16 kHz correctly', () => {
    const input = new Float32Array(4410);
    const resampled = resampleFloat32(input, 44100, 16000);
    expect(resampled.length).toBe(1600);
  });

  it('preserves length and samples when input is already 16 kHz', () => {
    const input = new Float32Array([0.1, -0.2, 0.5, -0.8]);
    const resampled = resampleFloat32(input, 16000, 16000);
    expect(resampled.length).toBe(input.length);
    expect(resampled[0]).toBeCloseTo(0.1, 5);
    expect(resampled[3]).toBeCloseTo(-0.8, 5);
  });

  it('maintains continuous resampling across variable-size AudioWorklet blocks', () => {
    const resampler = new StreamingResampler(48000, 16000);
    // Feed 1 second of 48 kHz audio in irregular block sizes (128, 256, 97, etc.)
    const totalInput = 48000;
    const signal = new Float32Array(totalInput);
    for (let i = 0; i < totalInput; i++) {
      signal[i] = Math.sin((2 * Math.PI * 500 * i) / 48000);
    }

    const blockSizes = [128, 256, 97, 300, 128];
    let offset = 0;
    let totalOutput = 0;
    let idx = 0;
    while (offset < totalInput) {
      const size = Math.min(blockSizes[idx % blockSizes.length], totalInput - offset);
      const out = resampler.process(signal.subarray(offset, offset + size));
      totalOutput += out.length;
      offset += size;
      idx++;
    }

    // ~16000 samples minus lookahead tail (< 50 samples)
    expect(totalOutput).toBeGreaterThan(15900);
    expect(totalOutput).toBeLessThanOrEqual(16000);
  });

  it('rejects invalid non-positive sample rates', () => {
    const input = new Float32Array(10);
    expect(() => resampleFloat32(input, 0, 16000)).toThrow();
    expect(() => resampleFloat32(input, 48000, -1)).toThrow();
    expect(() => new StreamingResampler(0, 16000)).toThrow();
  });

  it('converts normalized float32 to signed 16-bit PCM within bounds', () => {
    const input = new Float32Array([0.0, 1.0, -1.0, 0.5, -0.5]);
    const pcm = floatTo16BitPCM(input);

    expect(pcm[0]).toBe(0);
    expect(pcm[1]).toBe(32767);
    expect(pcm[2]).toBe(-32768);
    expect(pcm[3]).toBe(16384);
    expect(pcm[4]).toBe(-16384);
  });

  it('clamps out-of-range floats to avoid integer overflow', () => {
    const input = new Float32Array([1.5, -2.0, 999.0]);
    const pcm = floatTo16BitPCM(input);

    expect(pcm[0]).toBe(32767);
    expect(pcm[1]).toBe(-32768);
    expect(pcm[2]).toBe(32767);
  });

  it('calculates RMS correctly for silence and audio signals', () => {
    const silence = new Float32Array(320);
    expect(calculateRMS(silence)).toBe(0.0);

    const signal = new Float32Array([1.0, -1.0, 1.0, -1.0]);
    expect(calculateRMS(signal)).toBeCloseTo(1.0, 4);
  });
});
