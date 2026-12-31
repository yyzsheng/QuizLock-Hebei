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
    """学习页与家庭守护共享每个输出和应用的进入状态，最后一个持有者负责恢复。"""

    def __init__(self, directory, endpoint_factory=None, *, scan=None):
        from uuid import uuid4
        from audio_targets import AudioTarget, playback_targets

        self.directory = directory
        self.scan = scan or playback_targets
        if endpoint_factory is not None:
            self.scan = lambda: ([AudioTarget("out:default", "default", endpoint_factory())], [])
        self.key = uuid4().hex
        self.lease = None
        self.last_error = ""
        self.details = ""
        self._retry_after = 0.0

    def mute_for_lock(self):
        return self._change("all")

    def mute_apps_only(self):
        """离开孩子桌面后交还共享扬声器，仅保持孩子的应用静音。"""
        return self._change("apps")

    def restore(self):
        return self._change(None)

    @staticmethod
    def _valid(data):
        owners = data.get("owners", [])
        originals = data.get("originals", {})
        limited = data.get("apps_only", [])
        return (isinstance(owners, list) and isinstance(limited, list)
                and all(isinstance(k, str) and len(k) == 32 and k.isalnum() for k in owners)
                and all(k in owners for k in limited)
                and isinstance(originals, dict)
                and all(k.startswith(("out:", "app:")) and type(v) is bool
                        for k, v in originals.items())
                and type(data.get("original", False)) is bool
                and ("original" in data or "originals" in data))

    def _owners(self, data, mode):
        from PyQt6.QtCore import QLockFile

        owners = []
        for key in data.get("owners", []):
            if key == self.key:
                continue
            probe = QLockFile(str(self.directory / f"audio-{key}.lock"))
            probe.setStaleLockTime(0)
            if probe.tryLock(0):
                probe.unlock()
            else:
                owners.append(key)
        limited = [k for k in owners if k in data.get("apps_only", [])]
        if mode:
            if self.lease is None:
                lease = QLockFile(str(self.directory / f"audio-{self.key}.lock"))
                lease.setStaleLockTime(0)
                if not lease.tryLock(0):
                    raise RuntimeError("无法获取音频锁")
                self.lease = lease
            owners.append(self.key)
            if mode == "apps":
                limited.append(self.key)
        return sorted(owners), sorted(limited)

    def _change(self, mode):
        import time
        from PyQt6.QtCore import QLockFile
        from protected_state import load_state, save_state

        state = self.directory / "audio-state.json"
        backup = state.with_suffix(".bak")
        if not mode and not self.lease:
            if not state.exists() and not backup.exists():
                self.last_error = self.details = ""
                return True
            if time.monotonic() < self._retry_after:
                return not self.last_error
        self._retry_after = 0.0
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.last_error = str(exc)
            return False
        guard = QLockFile(str(self.directory / "audio-state.lock"))
        guard.setStaleLockTime(0)
        if not guard.tryLock(300):
            self.last_error = "等待音频状态锁超时"
            return False
        try:
            errors = []
            try:
                data = load_state(state, self._valid) or {}
            except ValueError:
                # 不猜测原始音量，也不让坏文件永久阻断后续静音。
                for path in (state, backup):
                    if path.exists():
                        path.replace(path.with_suffix(f".{time.time_ns()}.damaged"))
                data = {}
                errors.append("音频状态损坏，已隔离")
            owners, limited = self._owners(data, mode)
            if not mode and not self.lease and owners:
                self.last_error = self.details = ""
                return True
            targets, failures = self.scan()
            errors.extend(failures)
            originals = dict(data.get("originals", {}))
            legacy = {}
            if "original" in data:
                # v1.0.2 仅保存默认设备。绝不能将它的状态套到所有设备。
                if any(t.key == "out:default" for t in targets):
                    originals["out:default"] = data["original"]
                else:
                    from audio_targets import _identifier
                    from pycaw.pycaw import AudioUtilities
                    try:
                        originals["out:" + _identifier(AudioUtilities.GetSpeakers().id)] = data["original"]
                    except Exception as exc:
                        legacy["original"] = data["original"]
                        errors.append(f"default_output={exc!r}")
            full = len(owners) > len(limited)
            if full and not any(not t.is_app for t in targets):
                errors.append("未找到可控制的播放设备")

            changes, details = [], []
            for target in targets:
                mute = bool(owners) if target.is_app else full
                if target.key not in originals and (not mute or not target.active):
                    continue
                try:
                    before = bool(target.volume.GetMute())
                    originals.setdefault(target.key, before)
                    changes.append((target, before, mute))
                except Exception as exc:
                    errors.append(f"read[{target.name}]={exc!r}")

            # 在触发任何静音之前持久化原值，进程崩溃重启后也可以恢复。
            snapshot = dict(owners=owners, apps_only=limited, originals=originals.copy(), **legacy)
            if snapshot != data:
                save_state(state, snapshot)
            restored, failed = set(), set()
            for target, before, mute in changes:
                desired = mute or originals[target.key]
                try:
                    if before != desired:
                        target.volume.SetMute(int(desired), None)
                    after = bool(target.volume.GetMute())
                    kind = "app" if target.is_app else "output"
                    details.append(f"{kind}[{target.name}]={int(before)}->{int(after)}")
                    if after != desired:
                        raise RuntimeError("静音回读不符")
                    if not mute:
                        restored.add(target.key)
                except Exception as exc:
                    failed.add(target.key)
                    errors.append(f"verify[{target.name}]={exc!r}")
            for key in restored - failed:
                del originals[key]
            if not owners and not originals and not legacy:
                backup.unlink(missing_ok=True)
                state.unlink(missing_ok=True)
            elif originals != snapshot["originals"]:
                save_state(state, dict(snapshot, originals=originals))
            if not mode and self.lease:
                self.lease.unlock()
                self.lease = None
            if not owners and originals:
                # 拔出的设备或已关闭的播放器可稍后重新出现。
                details.append(f"pending_restore={len(originals)}")
                if not errors:
                    self._retry_after = time.monotonic() + 10
            self.details = " ".join(details)
            self.last_error = " ".join(errors)
            return not errors
        except Exception as exc:
            self.last_error = str(exc)
            self.details = ""
            return False
        finally:
            guard.unlock()
