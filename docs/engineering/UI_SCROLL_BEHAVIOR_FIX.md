# NudiSetu UI Bug Fix: Independent Log Auto-Follow & Viewport Scroll Stability

**Date:** 2026-12-17  
**Target Component:** NudiSetu Voice Simulator (`frontend/src/App.tsx`, `frontend/src/App.css`, `frontend/src/audio/logScroll.ts`)  
**Status:** Fixed, Unit-Tested (`33/33` Vitest), Built (`tsc -b && vite build`), Backend Regression Verified (`140/140` Pytest), Live Browser Verified

---

## 1. Root Cause Analysis

Inspection of `frontend/src/App.tsx` identified the exact cause of forced browser-page scrolling during active audio sessions:

```tsx
useEffect(() => {
  logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
}, [logs]);
```

- `Element.scrollIntoView({ behavior: 'smooth' })` scrolls **every scrollable ancestor** of the target element—including the browser document viewport—whenever `logs` updates.
- During microphone streaming, WebRTC VAD events (`speech_started` / `speech_ended`) and transport messages append continuously to `logs`, repeatedly pulling the viewport down away from **Session Transport Controls** (`▶ Start Session` / `⏹ Stop Session`).
- Additionally, `setLogs((prev) => [...prev.slice(-150), msg])` allowed up to `151` entries rather than a strict `150`-entry cap.

---

## 2. Solution & Files Modified

### 2.1 Created `frontend/src/audio/logScroll.ts`
- `isNearLogBottom(container, thresholdPx = 24)`: Computes `scrollHeight - scrollTop - clientHeight <= 24`.
- `appendBoundedLog(prev, entry, maxEntries = 150)`: Enforces a strict `150`-entry cap while retaining the newest/final session events.
- `LogScrollController`:
  - Tracks `shouldAutoFollow` (default `true`) and `hasUnseenMessages` (default `false`) without causing per-pixel re-renders unless UI state flips.
  - `handleScroll(container)`: Pauses auto-follow when user scrolls `> 24px` above bottom; resumes auto-follow when scrolled back within `24px`.
  - `onLogsUpdated(getContainer)`: Schedules a single `requestAnimationFrame` update setting `container.scrollTop = container.scrollHeight` ONLY when `shouldAutoFollow` is `true`; otherwise marks `hasUnseenMessages = true` and leaves `scrollTop` untouched.
  - `jumpToLatest(container)`: Restores `shouldAutoFollow = true`, clears `hasUnseenMessages`, and sets `container.scrollTop = container.scrollHeight` on the internal log container only.
  - `dispose()`: Cancels any pending `requestAnimationFrame` on unmount.

### 2.2 Modified `frontend/src/App.tsx` & `frontend/src/App.css`
- Removed `logsEndRef` and `scrollIntoView()` completely; zero `window.scrollTo()` or `scrollIntoView()` calls exist anywhere in the frontend.
- Attached `ref={logContainerRef}` and `onScroll={handleLogScroll}` directly to `.console-terminal`.
- Added understated header indicators when auto-follow is paused: `Auto-follow paused` badge and `↓ New messages` / `↓ Jump to latest` button.
- Bounded `.console-terminal` in `App.css` (`height: 240px; max-height: 240px; overflow-y: auto; overscroll-behavior: contain;`).
- Preserved all backend, VAD, AudioWorklet, resampling, framing, and database logic untouched.

### 2.3 Created `frontend/src/audio/__tests__/logScroll.test.ts`
Added 7 unit/render tests covering all 10 required invariants (auto-follow near bottom, pause on upward scroll, scroll position preservation, Jump-to-latest behavior, zero `window.scrollTo` / `scrollIntoView` in `App`, stop preservation, `dispose()` RAF cleanup on unmount, and strict 150-entry log cap).

---

## 3. Verification Summary

- **Frontend Vitest (`npm test`):** `5` test files passed, **`33 passed, 0 failed`** (`1.75s`).
- **Frontend Production Build (`npm run build`):** `tsc -b && vite build` passed with `0` errors (`35` modules transformed in `1.87s`).
- **Backend Python Regression (`.\.venv\Scripts\python.exe -m pytest -v`):** **`140 passed, 0 failed, 0 skipped, 1 warning`** (`6.03s`; `StarletteDeprecationWarning` in `tests/integration/test_audio_gateway.py:8`).
- **Live Browser Verification (`http://127.0.0.1:5173/`):**
  - Ran a `111.14 s` live microphone streaming session (`5,557` frames sent, `5,550` acked, `51` VAD speech segments, `47.80 s` speech-active duration, `0` dropped frames, `0` console errors).
  - Confirmed `window.scrollY = 0` remained completely stable at the top while `18+` log entries arrived.
  - Scrolled to log card (`window.scrollY = 569.6`), scrolled `.console-terminal` to `scrollTop = 0`, observed `Auto-follow paused` + `↓ New messages`, confirmed `.console-terminal` remained at `scrollTop = 0` while `6` new VAD log entries arrived (`scrollHeight: 3084 -> 3300`), clicked `↓ New messages` (scrolling only `.console-terminal` to the bottom while `window.scrollY` stayed `569.6`), scrolled back to top (`window.scrollY = 0`), clicked `⏹ Stop Session`, and verified all final transport and VAD metrics remained visible.
  - *Note on browser measurement method:* The webview browser runner did not support `page.evaluate`, so scroll offsets were verified via DOM element `boundingBox()` geometry and live visual state.
