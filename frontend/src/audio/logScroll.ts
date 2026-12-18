/**
 * Intelligent internal log scroll controller for NudiSetu Voice Simulator.
 * Keeps browser viewport scrolling strictly under user control while auto-following
 * the internal log container only when the user is near the bottom.
 */

export const DEFAULT_LOG_BOTTOM_THRESHOLD_PX = 24;
export const DEFAULT_MAX_LOG_ENTRIES = 150;

export interface ScrollContainerLike {
  scrollTop: number;
  readonly scrollHeight: number;
  readonly clientHeight: number;
}

export interface LogScrollUiState {
  isAutoFollowPaused: boolean;
  hasUnseenMessages: boolean;
}

/**
 * Computes whether a scrollable container is within `thresholdPx` of the bottom.
 */
export function isNearLogBottom(
  container: ScrollContainerLike,
  thresholdPx: number = DEFAULT_LOG_BOTTOM_THRESHOLD_PX
): boolean {
  const distanceFromBottom = container.scrollHeight - container.scrollTop - container.clientHeight;
  return distanceFromBottom <= thresholdPx;
}

/**
 * Appends a log entry while capping total retained lines to `maxEntries`.
 */
export function appendBoundedLog(
  prev: readonly string[],
  entry: string,
  maxEntries: number = DEFAULT_MAX_LOG_ENTRIES
): string[] {
  if (maxEntries <= 0) return [];
  if (prev.length < maxEntries) {
    return [...prev, entry];
  }
  return [...prev.slice(prev.length - (maxEntries - 1)), entry];
}

/**
 * Manages internal container auto-follow, pause-on-scroll-up, Jump-to-latest,
 * and requestAnimationFrame cleanup without touching window scroll or scrollIntoView().
 */
export class LogScrollController {
  private readonly thresholdPx: number;
  private readonly scheduleFrame: (cb: () => void) => number;
  private readonly cancelFrame: (id: number) => void;
  private readonly onUiStateChange?: (state: LogScrollUiState) => void;

  private shouldAutoFollow: boolean = true;
  private hasUnseenMessages: boolean = false;
  private pendingRafId: number | null = null;

  constructor(options?: {
    thresholdPx?: number;
    scheduleFrame?: (cb: () => void) => number;
    cancelFrame?: (id: number) => void;
    onUiStateChange?: (state: LogScrollUiState) => void;
  }) {
    this.thresholdPx = options?.thresholdPx ?? DEFAULT_LOG_BOTTOM_THRESHOLD_PX;
    this.scheduleFrame =
      options?.scheduleFrame ?? ((cb) => globalThis.requestAnimationFrame(cb));
    this.cancelFrame =
      options?.cancelFrame ?? ((id) => globalThis.cancelAnimationFrame(id));
    this.onUiStateChange = options?.onUiStateChange;
  }

  private emitState(): void {
    this.onUiStateChange?.({
      isAutoFollowPaused: !this.shouldAutoFollow,
      hasUnseenMessages: this.hasUnseenMessages,
    });
  }

  public getState(): LogScrollUiState {
    return {
      isAutoFollowPaused: !this.shouldAutoFollow,
      hasUnseenMessages: this.hasUnseenMessages,
    };
  }

  public handleScroll(container: ScrollContainerLike): void {
    const atBottom = isNearLogBottom(container, this.thresholdPx);
    const prevAutoFollow = this.shouldAutoFollow;
    const prevUnseen = this.hasUnseenMessages;

    if (atBottom) {
      this.shouldAutoFollow = true;
      this.hasUnseenMessages = false;
    } else {
      this.shouldAutoFollow = false;
      this.cancelPendingFrame();
    }

    if (prevAutoFollow !== this.shouldAutoFollow || prevUnseen !== this.hasUnseenMessages) {
      this.emitState();
    }
  }

  public onLogsUpdated(getContainer: () => ScrollContainerLike | null): void {
    if (!this.shouldAutoFollow) {
      if (!this.hasUnseenMessages) {
        this.hasUnseenMessages = true;
        this.emitState();
      }
      return;
    }

    this.cancelPendingFrame();
    this.pendingRafId = this.scheduleFrame(() => {
      this.pendingRafId = null;
      if (!this.shouldAutoFollow) return;
      const container = getContainer();
      if (container) {
        container.scrollTop = container.scrollHeight;
      }
    });
  }

  public jumpToLatest(container: ScrollContainerLike | null): void {
    this.cancelPendingFrame();
    const prevAutoFollow = this.shouldAutoFollow;
    const prevUnseen = this.hasUnseenMessages;

    this.shouldAutoFollow = true;
    this.hasUnseenMessages = false;

    if (container) {
      container.scrollTop = container.scrollHeight;
    }

    if (!prevAutoFollow || prevUnseen) {
      this.emitState();
    }
  }

  public reset(): void {
    this.cancelPendingFrame();
    const prevAutoFollow = this.shouldAutoFollow;
    const prevUnseen = this.hasUnseenMessages;
    this.shouldAutoFollow = true;
    this.hasUnseenMessages = false;
    if (!prevAutoFollow || prevUnseen) {
      this.emitState();
    }
  }

  public cancelPendingFrame(): void {
    if (this.pendingRafId !== null) {
      this.cancelFrame(this.pendingRafId);
      this.pendingRafId = null;
    }
  }

  public dispose(): void {
    this.cancelPendingFrame();
  }
}
