import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import App from '../../App';
import {
  appendBoundedLog,
  DEFAULT_LOG_BOTTOM_THRESHOLD_PX,
  DEFAULT_MAX_LOG_ENTRIES,
  isNearLogBottom,
  LogScrollController,
} from '../logScroll';

interface MockContainer {
  scrollTop: number;
  scrollHeight: number;
  clientHeight: number;
  scrollIntoView: ReturnType<typeof vi.fn>;
}

function makeFakeRaf() {
  let nextId = 1;
  const callbacks = new Map<number, () => void>();
  const scheduleFrame = vi.fn((cb: () => void) => {
    const id = nextId++;
    callbacks.set(id, cb);
    return id;
  });
  const cancelFrame = vi.fn((id: number) => {
    callbacks.delete(id);
  });
  const flushAll = () => {
    const pending = Array.from(callbacks.entries());
    callbacks.clear();
    for (const [, cb] of pending) cb();
  };
  return { scheduleFrame, cancelFrame, flushAll, pendingCount: () => callbacks.size };
}

describe('Intelligent Log Scroll Management', () => {
  it('1. follows new messages automatically when user is near the bottom (<= 24px)', () => {
    const raf = makeFakeRaf();
    const windowScrollTo = vi.fn();
    vi.stubGlobal('window', { scrollTo: windowScrollTo });

    const container: MockContainer = {
      scrollTop: 740,
      scrollHeight: 1000,
      clientHeight: 240, // distance = 1000 - 740 - 240 = 20px <= 24px
      scrollIntoView: vi.fn(),
    };
    expect(isNearLogBottom(container, DEFAULT_LOG_BOTTOM_THRESHOLD_PX)).toBe(true);

    const controller = new LogScrollController({
      scheduleFrame: raf.scheduleFrame,
      cancelFrame: raf.cancelFrame,
    });

    // Simulate new log arriving growing scrollHeight to 1080
    container.scrollHeight = 1080;
    controller.onLogsUpdated(() => container);
    raf.flushAll();

    expect(container.scrollTop).toBe(1080);
    expect(windowScrollTo).not.toHaveBeenCalled();
    expect(container.scrollIntoView).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });

  it('2 & 3. pauses auto-follow on upward scroll and preserves scroll position when new messages arrive', () => {
    const raf = makeFakeRaf();
    const uiStates: Array<{ isAutoFollowPaused: boolean; hasUnseenMessages: boolean }> = [];
    const container: MockContainer = {
      scrollTop: 760,
      scrollHeight: 1000,
      clientHeight: 240,
      scrollIntoView: vi.fn(),
    };

    const controller = new LogScrollController({
      scheduleFrame: raf.scheduleFrame,
      cancelFrame: raf.cancelFrame,
      onUiStateChange: (s) => uiStates.push(s),
    });

    // User scrolls upward 120px away from bottom
    container.scrollTop = 640; // distance = 1000 - 640 - 240 = 120px > 24px
    controller.handleScroll(container);

    expect(controller.getState().isAutoFollowPaused).toBe(true);
    expect(uiStates[uiStates.length - 1]).toEqual({
      isAutoFollowPaused: true,
      hasUnseenMessages: false,
    });

    // New messages arrive while paused
    container.scrollHeight = 1200;
    controller.onLogsUpdated(() => container);
    raf.flushAll();

    // Scroll position must remain preserved at 640 and unseen flag must become true
    expect(container.scrollTop).toBe(640);
    expect(controller.getState().hasUnseenMessages).toBe(true);
    expect(raf.scheduleFrame).not.toHaveBeenCalled();
  });

  it('4 & 5. Jump to latest re-enables auto-follow and scrolls only the internal log container', () => {
    const raf = makeFakeRaf();
    const windowScrollTo = vi.fn();
    vi.stubGlobal('window', { scrollTo: windowScrollTo });

    const container: MockContainer = {
      scrollTop: 200,
      scrollHeight: 1200,
      clientHeight: 240,
      scrollIntoView: vi.fn(),
    };

    const controller = new LogScrollController({
      scheduleFrame: raf.scheduleFrame,
      cancelFrame: raf.cancelFrame,
    });

    controller.handleScroll(container);
    controller.onLogsUpdated(() => container);
    expect(controller.getState().isAutoFollowPaused).toBe(true);
    expect(controller.getState().hasUnseenMessages).toBe(true);

    controller.jumpToLatest(container);

    expect(container.scrollTop).toBe(1200);
    expect(controller.getState()).toEqual({
      isAutoFollowPaused: false,
      hasUnseenMessages: false,
    });
    expect(windowScrollTo).not.toHaveBeenCalled();
    expect(container.scrollIntoView).not.toHaveBeenCalled();

    // Subsequent log updates auto-follow again
    container.scrollHeight = 1280;
    controller.onLogsUpdated(() => container);
    raf.flushAll();
    expect(container.scrollTop).toBe(1280);

    vi.unstubAllGlobals();
  });

  it('6 & 7. renders App simulator panel cleanly without invoking window.scrollTo or scrollIntoView', () => {
    const windowScrollTo = vi.fn();
    vi.stubGlobal('window', { scrollTo: windowScrollTo });

    const html = renderToStaticMarkup(React.createElement(App));
    expect(html).toContain('Errors &amp; Connection Messages');
    expect(html).toContain('console-terminal');
    expect(html).toContain('Start Session');
    expect(html).toContain('Stop Session');
    expect(windowScrollTo).not.toHaveBeenCalled();

    vi.unstubAllGlobals();
  });

  it('8. session stop updates preserve scroll pause state and do not force page/log jumps', () => {
    const raf = makeFakeRaf();
    const container: MockContainer = {
      scrollTop: 100,
      scrollHeight: 900,
      clientHeight: 240,
      scrollIntoView: vi.fn(),
    };

    const controller = new LogScrollController({
      scheduleFrame: raf.scheduleFrame,
      cancelFrame: raf.cancelFrame,
    });

    // User scrolled up inspecting earlier entries
    controller.handleScroll(container);
    // Final session stop log messages arrive
    let logs: string[] = ['Started', 'VAD speech_started', 'VAD speech_ended'];
    logs = appendBoundedLog(logs, 'Server session_stopped: 1500 frames, 30000 ms');
    logs = appendBoundedLog(logs, 'Audio session stopped cleanly. Microphone hardware released.');

    container.scrollHeight = 960;
    controller.onLogsUpdated(() => container);
    raf.flushAll();

    expect(logs[logs.length - 1]).toContain('Audio session stopped cleanly');
    expect(container.scrollTop).toBe(100);
    expect(container.scrollIntoView).not.toHaveBeenCalled();
  });

  it('9. dispose cancels any pending requestAnimationFrame cleanly on unmount', () => {
    const raf = makeFakeRaf();
    const container: MockContainer = {
      scrollTop: 760,
      scrollHeight: 1000,
      clientHeight: 240,
      scrollIntoView: vi.fn(),
    };

    const controller = new LogScrollController({
      scheduleFrame: raf.scheduleFrame,
      cancelFrame: raf.cancelFrame,
    });

    controller.onLogsUpdated(() => container);
    expect(raf.pendingCount()).toBe(1);

    controller.dispose();
    expect(raf.cancelFrame).toHaveBeenCalledTimes(1);
    expect(raf.pendingCount()).toBe(0);
  });

  it('10. bounded log history enforces cap while keeping latest final session events', () => {
    let logs: string[] = [];
    for (let i = 0; i < 250; i++) {
      logs = appendBoundedLog(logs, `event-${i}`, DEFAULT_MAX_LOG_ENTRIES);
    }

    expect(logs.length).toBe(DEFAULT_MAX_LOG_ENTRIES);
    expect(logs[0]).toBe(`event-${250 - DEFAULT_MAX_LOG_ENTRIES}`);
    expect(logs[logs.length - 1]).toBe('event-249');
  });
});
