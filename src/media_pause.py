"""Ask Windows media sessions to pause while Family Safety blocks the desktop.

This deliberately does not suspend arbitrary processes: editors and games may
need to save their state, and some applications do not expose media controls.
"""
from __future__ import annotations

import asyncio
import threading
import time
from typing import Callable

# The WinRT bindings load these namespaces dynamically. Explicit imports also
# ensure they are included in the frozen Windows executable.
import winrt.windows.foundation  # noqa: F401
import winrt.windows.foundation.collections  # noqa: F401
from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus,
)


async def pause_playing_sessions() -> tuple[int, int]:
    """Pause every session reporting playback; never toggle or auto-resume it."""
    manager = await GlobalSystemMediaTransportControlsSessionManager.request_async()
    playing = paused = 0
    for session in manager.get_sessions():
        try:
            if session.get_playback_info().playback_status != GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING:
                continue
            playing += 1
            if await asyncio.wait_for(session.try_pause_async(), timeout=3):
                paused += 1
        except Exception:
            # One unresponsive player must not prevent the others from pausing.
            continue
    return playing, paused


class MediaPauseController:
    """Poll asynchronously so a slow media app never blocks the lock watcher."""

    def __init__(
        self,
        pause: Callable[[], tuple[int, int]] | None = None,
        now: Callable[[], float] = time.monotonic,
        log: Callable[[str], None] | None = None,
        interval: float = 5.0,
    ) -> None:
        self._pause = pause or (lambda: asyncio.run(pause_playing_sessions()))
        self._now = now
        self._log = log or (lambda _message: None)
        self._interval = interval
        self._last_started = float("-inf")
        self._running = False
        self._mutex = threading.Lock()

    def pause_if_needed(self) -> None:
        with self._mutex:
            current = self._now()
            if self._running or current - self._last_started < self._interval:
                return
            self._running = True
            self._last_started = current
        threading.Thread(target=self._run, name="QuizLockMediaPause", daemon=True).start()

    def reset(self) -> None:
        """The next Family lock should attempt a pause immediately."""
        with self._mutex:
            self._last_started = float("-inf")

    def _run(self) -> None:
        try:
            playing, paused = self._pause()
            if playing:
                self._log(f"media_playing={playing} pause_accepted={paused}")
        except Exception as exc:
            self._log(f"media_pause_error={exc!r}")
        finally:
            with self._mutex:
                self._running = False
