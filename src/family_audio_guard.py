"""Mute media while the child's Windows session shows a secure lock screen.

Run in the tray app or as a standalone guard. Microsoft Family Safety remains
the authority for weekday/weekend screen-time limits.
"""
from __future__ import annotations

import ctypes
import os
import sys
import time
from ctypes import wintypes
from datetime import datetime
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QLockFile, QTimer

from audio_control import SharedAudioMute as SystemAudioMute
from config import APP_DATA_DIR
from media_pause import MediaPauseController


_DESKTOP_READOBJECTS = 0x0001
_UOI_NAME = 2
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_LOCK_FOREGROUND_PROCESSES = frozenset({"lockapp.exe", "logonui.exe", "wpcmon.exe"})
_RESTORE_STABLE_SECONDS = 15.0
_VERSION = "1.0.3"


def child_console_active() -> bool:
    """Only control the sound while this child's session owns the console."""
    if os.name != "nt":
        return False
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.ProcessIdToSessionId.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    kernel32.ProcessIdToSessionId.restype = wintypes.BOOL
    kernel32.WTSGetActiveConsoleSessionId.restype = wintypes.DWORD
    own_session = wintypes.DWORD()
    if not kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(own_session)):
        return False
    return own_session.value == kernel32.WTSGetActiveConsoleSessionId()


def secure_desktop_active() -> bool:
    """Detect Winlogon/UAC desktops while this child owns the console."""
    if not child_console_active():
        return False
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user32.OpenInputDesktop.restype = wintypes.HANDLE
    user32.GetUserObjectInformationW.argtypes = [
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    user32.GetUserObjectInformationW.restype = wintypes.BOOL
    user32.CloseDesktop.argtypes = [wintypes.HANDLE]
    user32.CloseDesktop.restype = wintypes.BOOL
    desktop = user32.OpenInputDesktop(0, False, _DESKTOP_READOBJECTS)
    if not desktop:
        return ctypes.get_last_error() == 5  # Access denied to secure desktop.
    try:
        name = ctypes.create_unicode_buffer(256)
        needed = wintypes.DWORD()
        if not user32.GetUserObjectInformationW(
            desktop, _UOI_NAME, name, ctypes.sizeof(name), ctypes.byref(needed)
        ):
            return False
        return name.value.casefold() != "default"
    finally:
        user32.CloseDesktop(desktop)


def foreground_process_name() -> str:
    """Return only the executable name, never the child's window title."""
    if not child_console_active():
        return ""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetForegroundWindow.restype = wintypes.HWND
    return _window_process(user32.GetForegroundWindow())


def _window_process(window) -> str:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    if not window:
        return ""
    pid = wintypes.DWORD()
    if not user32.GetWindowThreadProcessId(window, ctypes.byref(pid)):
        return ""
    process = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not process:
        return ""
    try:
        path = ctypes.create_unicode_buffer(32768)
        length = wintypes.DWORD(len(path))
        if not kernel32.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(length)):
            return ""
        return os.path.basename(path.value).casefold()
    finally:
        kernel32.CloseHandle(process)


def visible_lock_window() -> str:
    """Find a visible blocking window even if a launcher takes focus.

    Ignore hidden, minimized and DWM-cloaked LockApp windows, and small
    Family Safety notifications. Compare against the window's own monitor.
    """
    if os.name != "nt":
        return ""
    user = ctypes.WinDLL("user32", use_last_error=True)
    dwm = ctypes.WinDLL("dwmapi")
    hwnd = wintypes.HWND
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, hwnd, wintypes.LPARAM)

    class MonitorInfo(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("area", wintypes.RECT),
                    ("work", wintypes.RECT), ("flags", wintypes.DWORD)]

    user.EnumWindows.argtypes = [callback, wintypes.LPARAM]
    user.IsWindowVisible.argtypes = user.IsIconic.argtypes = [hwnd]
    user.GetWindowRect.argtypes = [hwnd, ctypes.POINTER(wintypes.RECT)]
    user.MonitorFromWindow.argtypes = [hwnd, wintypes.DWORD]
    user.MonitorFromWindow.restype = wintypes.HANDLE
    user.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MonitorInfo)]
    dwm.DwmGetWindowAttribute.argtypes = [hwnd, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD]
    found = ""

    @callback
    def visit(window, _):
        nonlocal found
        if not user.IsWindowVisible(window) or user.IsIconic(window):
            return True
        rect, info = wintypes.RECT(), MonitorInfo()
        info.size = ctypes.sizeof(info)
        monitor = user.MonitorFromWindow(window, 0)
        if not monitor or not user.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return True
        if not user.GetWindowRect(window, ctypes.byref(rect)):
            return True
        area = info.area
        width = min(area.right, rect.right) - max(area.left, rect.left)
        height = min(area.bottom, rect.bottom) - max(area.top, rect.top)
        if width < .8 * (area.right - area.left) or height < .8 * (area.bottom - area.top):
            return True
        name = _window_process(window)
        if name in _LOCK_FOREGROUND_PROCESSES:
            cloaked = wintypes.DWORD()
            if dwm.DwmGetWindowAttribute(window, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked)) == 0 and not cloaked.value:
                found = name
                return False
        return True

    user.EnumWindows(visit, 0)
    return found


def visible_foreground_window() -> bool:
    """A hidden launcher window is not evidence that the child has unlocked."""
    if not child_console_active():
        return False
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    window = user32.GetForegroundWindow()
    return bool(window and user32.IsWindowVisible(window))


def lock_reason(secure: bool, foreground: str) -> str:
    if secure:
        return "secure_desktop"
    if foreground.casefold() in _LOCK_FOREGROUND_PROCESSES:
        return "foreground:" + foreground.casefold()
    return ""


class FamilyAudioGuard:
    def __init__(
        self,
        locked: Callable[[], bool] = secure_desktop_active,
        audio: SystemAudioMute | None = None,
        foreground: Callable[[], str] = foreground_process_name,
        visible: Callable[[], bool] = visible_foreground_window,
        now: Callable[[], float] = time.monotonic,
        media: MediaPauseController | None = None,
        session_active: Callable[[], bool] = child_console_active,
        blocking_window: Callable[[], str] = visible_lock_window,
    ) -> None:
        self._locked = locked
        self._foreground = foreground
        self._visible = visible
        self._now = now
        self._audio = audio or SystemAudioMute(APP_DATA_DIR)
        self._media = media or MediaPauseController(log=self._log)
        self._session_active = session_active
        self._blocking_window = blocking_window
        self._last_report = ""
        self._report_at = 0.0
        self._previous_check: float | None = None
        self._away = False
        self._timer = QTimer()
        self._timer.timeout.connect(self.check)
        self._last_state: bool | None = None
        self._latched = False
        self._clear_since: float | None = None

    def start(self) -> None:
        self.check()
        self._timer.start(1000)

    def _report(self, locked, reason, success):
        detail = (f"lock={locked} console={not self._away} reason={reason} "
                  f"audio_ok={success} {self._audio.details} {self._audio.last_error}").strip()
        now = time.monotonic()
        if detail != self._last_report or (locked and now >= self._report_at):
            self._log(detail)
            self._last_report = detail
            self._report_at = now + 60

    def check(self) -> None:
        try:
            if not self._session_active():
                # Windows can leave the child's player running after switching
                # desktops. Release shared speakers, keep only their apps muted.
                # A session switch can happen between two timer samples,
                # before the lock window was observed. Never mute another
                # desktop's speakers or pause its media in this path.
                if not self._away and self._last_state is not None:
                    self._latched = True
                self._away = True
                self._clear_since = self._previous_check = None
                if self._last_state:
                    self._media.reset()
                self._last_state = False
                if self._latched:
                    success = self._audio.mute_apps_only()
                    self._report(True, "away_apps_only", success)
                else:
                    self._report(False, "away", self._audio.restore())
                return

            self._away = False
            foreground = self._foreground()
            reason = lock_reason(self._locked(), foreground)
            if not reason:
                blocker = self._blocking_window()
                if blocker:
                    reason = "visible:" + blocker
            if reason:
                self._latched = True
                self._clear_since = self._previous_check = None
            elif self._latched:
                if foreground and self._visible():
                    now = self._now()
                    # Sleep or a stalled GUI timer cannot count as visible time.
                    if self._previous_check is None or now - self._previous_check > 3:
                        self._clear_since = now
                    self._previous_check = now
                    if now - self._clear_since >= _RESTORE_STABLE_SECONDS:
                        self._latched = False
                        self._clear_since = self._previous_check = None
                else:
                    self._clear_since = self._previous_check = None
            locked = self._latched
            if locked:
                success = self._audio.mute_for_lock()
                self._media.pause_if_needed()
            else:
                success = self._audio.restore()
                if self._last_state:
                    self._media.reset()
            self._report(locked, reason or ("waiting_for_visible_desktop" if locked else "none"), success)
            self._last_state = locked
        except Exception as exc:
            self._clear_since = self._previous_check = None
            self._log(f"guard_error={exc!r}")

    def stop(self) -> None:
        self._timer.stop()
        self._media.reset()
        if not self._audio.restore():
            self._log(f"restore_error={self._audio.last_error}")

    @staticmethod
    def _log(message: str) -> None:
        try:
            APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
            with (APP_DATA_DIR / "audio-guard.log").open("a", encoding="utf-8") as stream:
                stream.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}\n")
        except OSError:
            pass


class GuardHost:
    """Share one monitor between the tray app and an existing standalone startup."""

    def __init__(self, mode: str):
        self.mode = mode
        self._lock = QLockFile(str(APP_DATA_DIR / "audio-guard.running.lock"))
        self._lock.setStaleLockTime(0)
        self._guard = None
        self._retry = QTimer()
        self._retry.setInterval(10000)
        self._retry.timeout.connect(self.start)

    def start(self) -> bool:
        if self._guard:
            return True
        if not self._lock.tryLock(0):
            if self.mode == "embedded" and not self._retry.isActive():
                FamilyAudioGuard._log(f"version={_VERSION} guard_busy=1 check_existing_guard=1")
                self._retry.start()
            return False
        self._retry.stop()
        self._guard = FamilyAudioGuard()
        FamilyAudioGuard._log(f"version={_VERSION} mode={self.mode} pid={os.getpid()} exe={sys.executable}")
        self._guard.start()
        return True

    def stop(self):
        self._retry.stop()
        if self._guard:
            self._guard.stop()
            self._guard = None
            self._lock.unlock()


def run() -> int:
    from PyQt6.QtWidgets import QApplication

    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    host = GuardHost("standalone")
    if not host.start():
        return 0
    app.aboutToQuit.connect(host.stop)
    try:
        return app.exec()
    finally:
        host.stop()
