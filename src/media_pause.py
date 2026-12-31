"""Ask Windows media sessions to pause while Family Safety blocks the desktop.

This deliberately does not suspend arbitrary processes: editors and games may
need to save their state, and some applications do not expose media controls.
"""
from __future__ import annotations

import asyncio
import threading
import time
from typing import Callable


async def pause_playing_sessions(manager=None, playing_status=None, cancelled=lambda: False):
    """Report pause requests and their observed outcome separately."""
    if manager is None:
        # Keep explicit imports so PyInstaller includes dynamic WinRT bindings.
        import winrt.windows.foundation  # noqa: F401
        import winrt.windows.foundation.collections  # noqa: F401
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus,
        )
        manager = await asyncio.wait_for(
            GlobalSystemMediaTransportControlsSessionManager.request_async(), timeout=5)
        playing_status = GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING

    observed = []
    accepted = unknown = 0
    for session in manager.get_sessions():
        if cancelled():
            break
        try:
            if session.get_playback_info().playback_status != playing_status:
                continue
            observed.append(session)
            if await asyncio.wait_for(session.try_pause_async(), timeout=3):
                accepted += 1
        except Exception:
            # One unresponsive player must not prevent the others from pausing.
            continue
    still_playing = 0
    if observed and not cancelled():
        await asyncio.sleep(0.5)
        for session in observed:
            try:
                if session.get_playback_info().playback_status == playing_status:
                    still_playing += 1
            except Exception:
                unknown += 1
    return len(observed), accepted, still_playing, unknown


class MediaPauseController:
    """Poll asynchronously so a slow media app never blocks the lock watcher."""

    def __init__(
        self,
        pause: Callable[[], tuple[int, int, int, int]] | None = None,
        now: Callable[[], float] = time.monotonic,
        log: Callable[[str], None] | None = None,
        interval: float = 5.0,
    ) -> None:
        self._pause = pause
        self._cancel = threading.Event()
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
            self._cancel = threading.Event()
            self._running = True
            self._last_started = current
        threading.Thread(target=self._run, name="QuizLockMediaPause", daemon=True).start()

    def reset(self) -> None:
        """The next Family lock should attempt a pause immediately."""
        with self._mutex:
            self._cancel.set()
            self._last_started = float("-inf")

    def _run(self) -> None:
        try:
            result = self._pause() if self._pause else asyncio.run(
                pause_playing_sessions(cancelled=self._cancel.is_set))
            playing, accepted, still, unknown = result
            if playing and not self._cancel.is_set():
                self._log(f"media_playing={playing} pause_accepted={accepted} "
                          f"still_playing={still} status_unknown={unknown}")
        except Exception as exc:
            self._log(f"media_pause_error={exc!r}")
        finally:
            with self._mutex:
                self._running = False
