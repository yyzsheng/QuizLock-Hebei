"""Mute media while the child's Windows session shows a secure lock screen.

This runs separately from QuizLock's learning overlay, so Microsoft Family
Safety can remain the authority for weekday/weekend screen-time limits.
"""
from __future__ import annotations

import ctypes
import os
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
_RESTORE_STABLE_SECONDS = 8.0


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
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.GetForegroundWindow.restype = wintypes.HWND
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
    window = user32.GetForegroundWindow()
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
    ) -> None:
        self._locked = locked
        self._foreground = foreground
        self._visible = visible
        self._now = now
        self._audio = audio or SystemAudioMute(APP_DATA_DIR)
        self._media = media or MediaPauseController(log=self._log)
        self._session_active = session_active
        self._timer = QTimer()
        self._timer.timeout.connect(self.check)
        self._last_state: bool | None = None
        self._latched = False
        self._clear_since: float | None = None

    def start(self) -> None:
        self.check()
        self._timer.start(1000)

    def check(self) -> None:
        try:
            if not self._session_active():
                # The parent may switch accounts while the child's time is up.
                # Do not keep the shared audio endpoint muted in their session.
                if self._last_state:
                    self._audio.restore()
                    self._media.reset()
                self._last_state = False
                self._latched = False
                self._clear_since = None
                return
            secure = self._locked()
            foreground = self._foreground()
            reason = lock_reason(secure, foreground)
            if reason:
                self._latched = True
                self._clear_since = None
            elif self._latched:
                # Family Safety can leave a hidden PowerShell launcher as the
                # foreground window while its time-limit screen stays visible.
                # Do not restore sound until a real app has the visible desktop
                # for several consecutive checks.
                if self._visible():
                    if self._clear_since is None:
                        self._clear_since = self._now()
                    elif self._now() - self._clear_since >= _RESTORE_STABLE_SECONDS:
                        self._latched = False
                        self._clear_since = None
                else:
                    self._clear_since = None
            locked = self._latched
            if locked:
                success = self._audio.mute_for_lock()
                self._media.pause_if_needed()
            else:
                success = self._audio.restore()
                if self._last_state:
                    self._media.reset()
            if locked != self._last_state or not success:
                detail = reason or ("waiting_for_visible_desktop" if locked else "none")
                self._log(f"lock={locked} reason={detail} audio_ok={success} {self._audio.last_error}")
            self._last_state = locked
        except Exception as exc:
            self._log(f"guard_error={exc!r}")

    def stop(self) -> None:
        self._timer.stop()
        self._audio.restore()

    @staticmethod
    def _log(message: str) -> None:
        try:
            APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
            with (APP_DATA_DIR / "audio-guard.log").open("a", encoding="utf-8") as stream:
                stream.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}\n")
        except OSError:
            pass


def run() -> int:
    from PyQt6.QtWidgets import QApplication

    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    instance_lock = QLockFile(str(APP_DATA_DIR / "audio-guard.running.lock"))
    instance_lock.setStaleLockTime(0)
    if not instance_lock.tryLock(0):
        return 0
    guard = FamilyAudioGuard()
    app.aboutToQuit.connect(guard.stop)
    guard.start()
    try:
        return app.exec()
    finally:
        guard.stop()
        instance_lock.unlock()
