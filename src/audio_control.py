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
