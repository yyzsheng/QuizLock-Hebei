"""Windows 主音频静音控制；音频接口失败时不会影响锁屏。"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any, Optional


def _default_endpoint() -> Any:
    from pycaw.pycaw import AudioUtilities

    return AudioUtilities.GetSpeakers().EndpointVolume


class SystemAudioMute:
    """锁屏期间静音，并在解锁时恢复进入锁屏前的静音状态。"""

    def __init__(self, endpoint_factory: Callable[[], Any] = _default_endpoint) -> None:
        self._endpoint_factory = endpoint_factory
        self._endpoint: Optional[Any] = None
        self._previous_muted: Optional[bool] = None
        self._active = False
        self.last_error = ""

    @property
    def active(self) -> bool:
        return self._active

    def mute_for_lock(self) -> bool:
        # show_lock 可能在家长取消放行后再次调用，不能覆盖最初状态。
        if self._active:
            try:
                if self._endpoint is not None and not bool(self._endpoint.GetMute()):
                    self._endpoint.SetMute(1, None)
                self.last_error = ""
                return True
            except Exception as exc:
                self.last_error = str(exc)
                return False
        try:
            endpoint = self._endpoint_factory()
            previous = bool(endpoint.GetMute())
            endpoint.SetMute(1, None)
            self._endpoint = endpoint
            self._previous_muted = previous
            self._active = True
            self.last_error = ""
            return True
        except Exception as exc:  # 音频设备缺失不应阻止锁屏
            self._endpoint = None
            self._previous_muted = None
            self._active = False
            self.last_error = str(exc)
            return False

    def restore(self) -> bool:
        if not self._active:
            return True
        endpoint = self._endpoint
        previous = self._previous_muted
        try:
            if endpoint is not None and previous is not None:
                endpoint.SetMute(1 if previous else 0, None)
            self.last_error = ""
            return True
        except Exception as exc:
            self.last_error = str(exc)
            return False
        finally:
            self._endpoint = None
            self._previous_muted = None
            self._active = False


class SharedAudioMute:
    """两个进程共享原始静音值。每个持有者以独立的 Qt 锁标识存活。"""

    def __init__(self, directory, endpoint_factory=_default_endpoint):
        from uuid import uuid4
        self.directory = directory
        self.factory = endpoint_factory
        self.key = uuid4().hex
        self.lease = None
        self.last_error = ""

    def mute_for_lock(self):
        return self._change(True)

    def restore(self):
        return self._change(False)

    def _change(self, acquire):
        import json
        from PyQt6.QtCore import QLockFile
        state = self.directory / "audio-state.json"
        if not acquire and not self.lease and not state.exists():
            return True
        guard = QLockFile(str(self.directory / "audio-state.lock"))
        guard.setStaleLockTime(0)
        if not guard.tryLock(300):
            self.last_error = "等待音频状态锁超时"
            return False
        try:
            data = json.loads(state.read_text(encoding="utf-8")) if state.exists() else {}
            owners = []
            for key in data.get("owners", []):
                if key == self.key:
                    continue
                if len(key) != 32 or not key.isalnum():
                    raise ValueError("音频状态记录损坏")
                probe = QLockFile(str(self.directory / f"audio-{key}.lock"))
                probe.setStaleLockTime(0)
                if probe.tryLock(0):
                    probe.unlock()
                else:
                    owners.append(key)
            if acquire:
                if self.lease is None:
                    lease = QLockFile(str(self.directory / f"audio-{self.key}.lock"))
                    lease.setStaleLockTime(0)
                    if not lease.tryLock(0):
                        raise RuntimeError("无法获取音频锁")
                    self.lease = lease
                owners.append(self.key)
            if not acquire and self.lease is None and owners:
                return True
            endpoint = self.factory()
            muted = bool(endpoint.GetMute())
            original = data.get("original", muted)
            if owners and data.get("owners") != owners:
                tmp = state.with_suffix(".tmp")
                tmp.write_text(json.dumps(dict(owners=owners, original=original)), encoding="utf-8")
                tmp.replace(state)
            target = True if owners else original
            if muted != target:
                endpoint.SetMute(int(target), None)
            if not owners:
                state.unlink(missing_ok=True)
            if not acquire and self.lease:
                self.lease.unlock()
                self.lease = None
            self.last_error = ""
            return True
        except Exception as exc:
            self.last_error = str(exc)
            return False
        finally:
            guard.unlock()
