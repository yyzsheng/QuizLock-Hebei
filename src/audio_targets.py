"""枚举 Windows 播放设备和本登录会话的应用音量，不访问录音设备。"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import hashlib
import os
from typing import Any


@dataclass
class AudioTarget:
    key: str
    name: str
    volume: Any
    active: bool = True

    @property
    def is_app(self) -> bool:
        return self.key.startswith("app:")


def _session_id(pid: int) -> int:
    result = wintypes.DWORD()
    if not ctypes.windll.kernel32.ProcessIdToSessionId(pid, ctypes.byref(result)):
        raise OSError("无法识别 Windows 登录会话")
    return result.value


def _identifier(value: str) -> str:
    # Core Audio 标识符可能包含完整应用路径，状态文件只需可重复匹配的键。
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _add_apps(device, targets, errors, own_session):
    from pycaw.constants import AudioSessionState
    from pycaw.pycaw import AudioSession, IAudioSessionControl2

    sessions = device.AudioSessionManager.GetSessionEnumerator()
    for i in range(sessions.GetCount()):
        try:
            control = sessions.GetSession(i).QueryInterface(IAudioSessionControl2)
            session = AudioSession(control)
            pid = session.ProcessId
            if not pid or session.State == AudioSessionState.Expired:
                continue
            if _session_id(pid) != own_session:
                continue
            name = f"pid-{pid}"
            try:
                name = session.Process.name()
            except Exception:
                pass  # 程序名称不可读时仍可控制已确认归属的会话。
            # 会话实例可能重建。使用持久标识符找回应用在此设备的静音设置。
            key = "app:" + _identifier(device.id + "\0" + session.Identifier)
            targets.append(AudioTarget(key, name, session.SimpleAudioVolume,
                                       session.State == AudioSessionState.Active))
        except Exception as exc:
            errors.append(f"session[{i}]={exc!r}")


def playback_targets() -> tuple[list[AudioTarget], list[str]]:
    from pycaw.pycaw import AudioDevice, AudioUtilities, DEVICE_STATE, EDataFlow

    targets, errors = [], []
    devices = AudioUtilities.GetDeviceEnumerator().EnumAudioEndpoints(
        EDataFlow.eRender.value, DEVICE_STATE.ACTIVE.value)
    for i in range(devices.GetCount()):
        try:
            raw = devices.Item(i)
            try:
                device = AudioUtilities.CreateDevice(raw)
            except Exception:
                # 某些驱动的属性表不可读，仍可使用 IMMDevice 的音量接口。
                device = AudioDevice(raw.GetId(), raw.GetState(), {}, raw)
        except Exception as exc:
            errors.append(f"device[{i}]={exc!r}")
            continue
        name = device.FriendlyName or f"output-{i}"
        try:
            targets.append(AudioTarget("out:" + _identifier(device.id), name, device.EndpointVolume))
        except Exception as exc:
            errors.append(f"endpoint[{name}]={exc!r}")
        try:
            _add_apps(device, targets, errors, _session_id(os.getpid()))
        except Exception as exc:
            errors.append(f"sessions[{name}]={exc!r}")
    return targets, errors
