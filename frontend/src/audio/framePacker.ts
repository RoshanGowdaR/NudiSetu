/**
 * Audio frame accumulator, binary protocol packer, and backpressure-aware sender for NudiSetu.
 * Packs canonical 648-byte binary frames:
 * - 8-byte big-endian header: uint32 sequence_number, uint32 sample_count (320)
 * - 640-byte little-endian PCM S16LE payload
 */

import {
  AUDIO_HEADER_BYTES,
  AUDIO_SAMPLES_PER_FRAME,
  AUDIO_TOTAL_FRAME_BYTES,
} from './constants';

/**
 * Packs a single validated 320-sample Int16 PCM frame with its 8-byte big-endian header.
 */
export function packBinaryAudioFrame(
  sequenceNumber: number,
  samples: Int16Array | readonly number[]
): ArrayBuffer {
  if (!Number.isInteger(sequenceNumber) || sequenceNumber < 0) {
    throw new Error('sequenceNumber must be a non-negative integer');
  }
  if (samples.length !== AUDIO_SAMPLES_PER_FRAME) {
    throw new Error(
      `Expected exactly ${AUDIO_SAMPLES_PER_FRAME} samples per frame, got ${samples.length}`
    );
  }

  const frameBuffer = new ArrayBuffer(AUDIO_TOTAL_FRAME_BYTES);
  const view = new DataView(frameBuffer);

  view.setUint32(0, sequenceNumber, false);
  view.setUint32(4, AUDIO_SAMPLES_PER_FRAME, false);

  for (let s = 0; s < AUDIO_SAMPLES_PER_FRAME; s++) {
    view.setInt16(AUDIO_HEADER_BYTES + s * 2, samples[s], true);
  }

  return frameBuffer;
}

export class AudioFramePacker {
  private buffer: number[] = [];
  private sequenceNumber: number = 0;
  private readonly maxBufferSize: number;

  constructor(initialSequence: number = 0, maxBufferSize: number = 3200) {
    this.sequenceNumber = initialSequence;
    this.maxBufferSize = maxBufferSize; // 3200 samples = 200 ms max safety buffer
  }

  /**
   * Reset internal buffer and sequence counter.
   */
  public reset(initialSequence: number = 0): void {
    this.buffer = [];
    this.sequenceNumber = initialSequence;
  }

  /**
   * Current sequence number to be assigned to the next packed frame.
   */
  public getNextSequence(): number {
    return this.sequenceNumber;
  }

  /**
   * Ingest incoming Int16 PCM samples and extract all complete 320-sample frames.
   * Returns an array of canonical 648-byte ArrayBuffers.
   */
  public pushSamples(samples: Int16Array | number[]): ArrayBuffer[] {
    for (let i = 0; i < samples.length; i++) {
      this.buffer.push(samples[i]);
    }

    // Safety bounds: trim oldest samples if buffer exceeds safety cap
    if (this.buffer.length > this.maxBufferSize) {
      this.buffer = this.buffer.slice(this.buffer.length - this.maxBufferSize);
    }

    const readyFrames: ArrayBuffer[] = [];

    while (this.buffer.length >= AUDIO_SAMPLES_PER_FRAME) {
      const frameSamples = this.buffer.splice(0, AUDIO_SAMPLES_PER_FRAME);
      readyFrames.push(packBinaryAudioFrame(this.sequenceNumber, frameSamples));
      this.sequenceNumber++;
    }

    return readyFrames;
  }

  /**
   * Flush any remaining incomplete samples at session stop by zero-padding to 320 samples,
   * or discard if padWithSilence is false.
   */
  public flushRemaining(padWithSilence: boolean = true): ArrayBuffer | null {
    if (this.buffer.length === 0) {
      return null;
    }

    const remaining = this.buffer.splice(0, this.buffer.length);
    if (!padWithSilence) {
      return null;
    }

    const padded = new Int16Array(AUDIO_SAMPLES_PER_FRAME);
    for (let i = 0; i < remaining.length; i++) {
      padded[i] = remaining[i];
    }
    const frame = packBinaryAudioFrame(this.sequenceNumber, padded);
    this.sequenceNumber++;
    return frame;
  }

  /**
   * Number of remaining samples waiting for the next complete frame.
   */
  public get pendingSampleCount(): number {
    return this.buffer.length;
  }
}

export interface BackpressureSendResult {
  sent: number;
  dropped: number;
  bytesSent: number;
}

/**
 * Bounded outgoing frame queue with backpressure protection.
 * Assigns contiguous sequence numbers ONLY to frames that are actually transmitted,
 * ensuring server sequence continuity even when frames are dropped due to congestion.
 */
export class BackpressureFrameTransmitter {
  private readonly maxBufferedBytes: number;
  private readonly maxQueueFrames: number;
  private queue: Int16Array[] = [];
  private nextSequence: number = 0;
  private droppedFrames: number = 0;

  constructor(
    maxBufferedBytes: number = 16384,
    maxQueueFrames: number = 25,
    initialSequence: number = 0
  ) {
    this.maxBufferedBytes = maxBufferedBytes;
    this.maxQueueFrames = maxQueueFrames;
    this.nextSequence = initialSequence;
  }

  public reset(initialSequence: number = 0): void {
    this.queue = [];
    this.nextSequence = initialSequence;
    this.droppedFrames = 0;
  }

  public get sequenceNumber(): number {
    return this.nextSequence;
  }

  public get totalDropped(): number {
    return this.droppedFrames;
  }

  public get queuedCount(): number {
    return this.queue.length;
  }

  /**
   * Enqueue a 320-sample Int16 PCM frame and flush as many frames as transport backpressure allows.
   */
  public enqueueAndFlush(
    pcmSamples: Int16Array,
    getBufferedAmount: () => number,
    sendBinary: (buffer: ArrayBuffer) => void
  ): BackpressureSendResult {
    if (pcmSamples.length !== AUDIO_SAMPLES_PER_FRAME) {
      throw new Error(
        `Expected ${AUDIO_SAMPLES_PER_FRAME} samples per frame, got ${pcmSamples.length}`
      );
    }

    if (this.queue.length >= this.maxQueueFrames) {
      // Bounded queue full: drop oldest queued frame before accepting the newest frame
      this.queue.shift();
      this.droppedFrames++;
    }
    this.queue.push(pcmSamples);

    return this.flush(getBufferedAmount, sendBinary);
  }

  /**
   * Flush queued frames while WebSocket bufferedAmount remains below maxBufferedBytes.
   */
  public flush(
    getBufferedAmount: () => number,
    sendBinary: (buffer: ArrayBuffer) => void
  ): BackpressureSendResult {
    let sent = 0;
    let dropped = 0;
    let bytesSent = 0;

    while (this.queue.length > 0) {
      if (getBufferedAmount() > this.maxBufferedBytes) {
        // Transport congested: drop oldest frame so real-time audio stays fresh and queue stays bounded
        this.queue.shift();
        this.droppedFrames++;
        dropped++;
        continue;
      }

      const samples = this.queue.shift()!;
      const packet = packBinaryAudioFrame(this.nextSequence, samples);
      sendBinary(packet);
      this.nextSequence++;
      sent++;
      bytesSent += packet.byteLength;
    }

    return { sent, dropped, bytesSent };
  }
}
