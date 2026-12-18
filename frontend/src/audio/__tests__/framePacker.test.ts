import { describe, expect, it } from 'vitest';
import {
  AUDIO_HEADER_BYTES,
  AUDIO_SAMPLES_PER_FRAME,
  AUDIO_TOTAL_FRAME_BYTES,
} from '../constants';
import {
  AudioFramePacker,
  BackpressureFrameTransmitter,
  packBinaryAudioFrame,
} from '../framePacker';

describe('AudioFramePacker, Binary Frame Builder, and Backpressure Transmitter', () => {
  it('accumulates and packs exact 648-byte binary frames', () => {
    const packer = new AudioFramePacker(0);
    const samples = new Int16Array(AUDIO_SAMPLES_PER_FRAME);
    for (let i = 0; i < samples.length; i++) {
      samples[i] = i * 10;
    }

    const frames = packer.pushSamples(samples);
    expect(frames.length).toBe(1);

    const frame = frames[0];
    expect(frame.byteLength).toBe(AUDIO_TOTAL_FRAME_BYTES); // 648 bytes

    const view = new DataView(frame);
    const seq = view.getUint32(0, false);
    const count = view.getUint32(4, false);
    expect(seq).toBe(0);
    expect(count).toBe(AUDIO_SAMPLES_PER_FRAME); // 320

    const firstSample = view.getInt16(AUDIO_HEADER_BYTES, true);
    const secondSample = view.getInt16(AUDIO_HEADER_BYTES + 2, true);
    expect(firstSample).toBe(0);
    expect(secondSample).toBe(10);
  });

  it('validates input constraints in packBinaryAudioFrame', () => {
    expect(() => packBinaryAudioFrame(-1, new Int16Array(320))).toThrow();
    expect(() => packBinaryAudioFrame(0, new Int16Array(319))).toThrow();
  });

  it('increments sequence numbers monotonically', () => {
    const packer = new AudioFramePacker(100);
    const samples = new Int16Array(AUDIO_SAMPLES_PER_FRAME * 2);

    const frames = packer.pushSamples(samples);
    expect(frames.length).toBe(2);

    const view0 = new DataView(frames[0]);
    const view1 = new DataView(frames[1]);

    expect(view0.getUint32(0, false)).toBe(100);
    expect(view1.getUint32(0, false)).toBe(101);
    expect(packer.getNextSequence()).toBe(102);
  });

  it('buffers incomplete chunks across push calls without dropping samples', () => {
    const packer = new AudioFramePacker(0);

    const part1 = new Int16Array(200);
    const frames1 = packer.pushSamples(part1);
    expect(frames1.length).toBe(0);
    expect(packer.pendingSampleCount).toBe(200);

    const part2 = new Int16Array(200);
    const frames2 = packer.pushSamples(part2);
    expect(frames2.length).toBe(1);
    expect(packer.pendingSampleCount).toBe(80);

    const part3 = new Int16Array(240);
    const frames3 = packer.pushSamples(part3);
    expect(frames3.length).toBe(1);
    expect(packer.pendingSampleCount).toBe(0);
  });

  it('flushes incomplete frame at stop zero-padded to 320 samples', () => {
    const packer = new AudioFramePacker(0);
    const partial = new Int16Array(100);
    partial[0] = 1234;
    partial[99] = -4321;

    expect(packer.pushSamples(partial).length).toBe(0);
    expect(packer.pendingSampleCount).toBe(100);

    const flushed = packer.flushRemaining(true);
    expect(flushed).not.toBeNull();
    expect(flushed!.byteLength).toBe(AUDIO_TOTAL_FRAME_BYTES);
    expect(packer.pendingSampleCount).toBe(0);

    const view = new DataView(flushed!);
    expect(view.getUint32(0, false)).toBe(0);
    expect(view.getUint32(4, false)).toBe(320);
    expect(view.getInt16(AUDIO_HEADER_BYTES, true)).toBe(1234);
    expect(view.getInt16(AUDIO_HEADER_BYTES + 99 * 2, true)).toBe(-4321);
    expect(view.getInt16(AUDIO_HEADER_BYTES + 100 * 2, true)).toBe(0);
  });

  it('enforces buffer safety cap to prevent unbounded accumulation', () => {
    const maxBuffer = 1000;
    const packer = new AudioFramePacker(0, maxBuffer);

    const excess = new Int16Array(319);
    for (let i = 0; i < 15; i++) {
      packer.pushSamples(excess);
    }

    expect(packer.pendingSampleCount).toBeLessThanOrEqual(maxBuffer);
  });

  it('resets buffer and sequence number correctly', () => {
    const packer = new AudioFramePacker(0);
    packer.pushSamples(new Int16Array(200));
    expect(packer.pendingSampleCount).toBe(200);

    packer.reset(50);
    expect(packer.pendingSampleCount).toBe(0);
    expect(packer.getNextSequence()).toBe(50);
  });

  it('drops frames on backpressure while maintaining contiguous sequence numbers on transmitted frames', () => {
    const transmitter = new BackpressureFrameTransmitter(1000, 3, 0);
    const sentPackets: ArrayBuffer[] = [];
    let simulatedBufferedAmount = 0;

    const frameA = new Int16Array(320).fill(1);
    const frameB = new Int16Array(320).fill(2);
    const frameC = new Int16Array(320).fill(3);
    const frameD = new Int16Array(320).fill(4);

    // Frame A transmitted normally (seq 0)
    const r1 = transmitter.enqueueAndFlush(
      frameA,
      () => simulatedBufferedAmount,
      (buf) => sentPackets.push(buf)
    );
    expect(r1.sent).toBe(1);
    expect(r1.dropped).toBe(0);

    // Congestion spikes above 1000 bytes: Frame B and Frame C must be dropped
    simulatedBufferedAmount = 5000;
    const r2 = transmitter.enqueueAndFlush(
      frameB,
      () => simulatedBufferedAmount,
      (buf) => sentPackets.push(buf)
    );
    const r3 = transmitter.enqueueAndFlush(
      frameC,
      () => simulatedBufferedAmount,
      (buf) => sentPackets.push(buf)
    );
    expect(r2.sent).toBe(0);
    expect(r2.dropped).toBe(1);
    expect(r3.sent).toBe(0);
    expect(r3.dropped).toBe(1);
    expect(transmitter.totalDropped).toBe(2);

    // Congestion clears: Frame D transmits with contiguous sequence number 1 (NOT 3!)
    simulatedBufferedAmount = 0;
    const r4 = transmitter.enqueueAndFlush(
      frameD,
      () => simulatedBufferedAmount,
      (buf) => sentPackets.push(buf)
    );
    expect(r4.sent).toBe(1);
    expect(sentPackets.length).toBe(2);

    const view0 = new DataView(sentPackets[0]);
    const view1 = new DataView(sentPackets[1]);
    expect(view0.getUint32(0, false)).toBe(0);
    expect(view1.getUint32(0, false)).toBe(1);
    expect(view1.getInt16(AUDIO_HEADER_BYTES, true)).toBe(4);
  });
});
