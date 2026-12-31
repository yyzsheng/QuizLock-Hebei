"""QuizLock 学习闯关版配置管理。"""
from __future__ import annotations

import hashlib
import hmac
from protected_state import load_state, save_state
import os
from copy import deepcopy
from datetime import date
from pathlib import Path
from typing import Any


APP_DATA_DIR = Path(os.environ.get("QUIZLOCK_DATA_DIR", str(Path.home() / ".quizlock_hebei")))
CONFIG_FILE = APP_DATA_DIR / "config.json"
DEFAULT_ADMIN_PASSWORD = "quizlock123"
_PASSWORD_ROUNDS = 240_000

DEFAULTS: dict[str, Any] = {
    "password_salt": "",
    "password_hash": "",
    "daily_screen_minutes": 120,
    "reward_minutes": 15,
    "challenge_questions": 20,
    "minimum_accuracy": 80,
    "grade_band": "grade_8_hebei",
    "learning_mode": "exploration",
    "study_gate_enabled": False,
    "base_minutes": 60,
    "family_schedule_enabled": False,
    "family_audio_guard": True,
    "family_weekday_minutes": 60,
    "family_weekend_minutes": 120,
    "family_extra_minutes": 40,
    "exploration_reward_minutes": 10,
    "content_version": 3,
    "lock_on_startup": True,
    "start_with_windows": False,
    "tray_icon_visible": True,
}


class Config:
    def __init__(self) -> None:
        self._data: dict[str, Any] = deepcopy(DEFAULTS)
        self._needs_grade7_migration = False
        self.load()

        # 首次运行，或从原版 QuizLock 的明文密码配置迁移。
        legacy_password = self._data.pop("admin_password", None)
        changed = self._needs_grade7_migration or legacy_password is not None
        if self._needs_grade7_migration:
            # 升级只更新内容版本，保留家长已经选择的年级。
            self._data["content_version"] = 3
        if not self._data.get("password_hash"):
            self.set_password(str(legacy_password or DEFAULT_ADMIN_PASSWORD))
            changed = True
        if changed:
            self.save()

    def load(self) -> None:
        def valid(data):
            for name, default in DEFAULTS.items():
                if name in data and type(default) in (int, bool) and type(data[name]) != type(default):
                    return False
            if data.get("learning_mode", "legacy") not in ("legacy", "exploration"):
                return False
            if data.get("admin_password") and not data.get("password_hash"):
                return True
            salt = bytes.fromhex(data.get("password_salt", ""))
            digest = bytes.fromhex(data.get("password_hash", ""))
            return bool(salt) and len(digest) == 32 and digest.hex() == data["password_hash"]

        stored = load_state(CONFIG_FILE, valid)
        if stored is None:
            return
        try:
            self._needs_grade7_migration = int(stored.get("content_version", 0)) < 3
        except (TypeError, ValueError):
            self._needs_grade7_migration = True
        stored.setdefault("learning_mode", "legacy")
        self._data.update(stored)

    def save(self) -> None:
        save_state(CONFIG_FILE, self._data)

    def verify_password(self, password: str) -> bool:
        try:
            salt = bytes.fromhex(str(self._data["password_salt"]))
            expected = str(self._data["password_hash"])
        except (KeyError, ValueError):
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, _PASSWORD_ROUNDS
        ).hex()
        return hmac.compare_digest(actual, expected)

    def set_password(self, password: str) -> None:
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, _PASSWORD_ROUNDS
        )
        self._data["password_salt"] = salt.hex()
        self._data["password_hash"] = digest.hex()

    @property
    def uses_default_password(self) -> bool:
        return self.verify_password(DEFAULT_ADMIN_PASSWORD)

    @property
    def daily_screen_minutes(self) -> int:
        return int(self._data.get("daily_screen_minutes", 120))

    @daily_screen_minutes.setter
    def daily_screen_minutes(self, value: int) -> None:
        self._data["daily_screen_minutes"] = max(15, min(480, int(value)))

    @property
    def reward_minutes(self) -> int:
        return int(self._data.get("reward_minutes", 15))

    @reward_minutes.setter
    def reward_minutes(self, value: int) -> None:
        self._data["reward_minutes"] = max(1, min(120, int(value)))

    @property
    def challenge_questions(self) -> int:
        return int(self._data.get("challenge_questions", 20))

    @challenge_questions.setter
    def challenge_questions(self, value: int) -> None:
        self._data["challenge_questions"] = max(5, min(50, int(value)))

    @property
    def minimum_accuracy(self) -> int:
        return int(self._data.get("minimum_accuracy", 80))

    @minimum_accuracy.setter
    def minimum_accuracy(self, value: int) -> None:
        self._data["minimum_accuracy"] = max(50, min(100, int(value)))

    @property
    def grade_band(self) -> str:
        value = str(self._data.get("grade_band", "grade_7_hebei"))
        return value if value in {"grade_7_hebei", "grade_8_hebei"} else "grade_7_hebei"

    @grade_band.setter
    def grade_band(self, value: str) -> None:
        if value in {"grade_7_hebei", "grade_8_hebei"}:
            self._data["grade_band"] = value
            self._data["content_version"] = 3

    @property
    def lock_on_startup(self) -> bool:
        return bool(self._data.get("lock_on_startup", True))

    @lock_on_startup.setter
    def lock_on_startup(self, value: bool) -> None:
        self._data["lock_on_startup"] = bool(value)

    @property
    def start_with_windows(self) -> bool:
        return bool(self._data.get("start_with_windows", False))

    @start_with_windows.setter
    def start_with_windows(self, value: bool) -> None:
        self._data["start_with_windows"] = bool(value)

    @property
    def tray_icon_visible(self) -> bool:
        return bool(self._data.get("tray_icon_visible", True))

    @property
    def learning_mode(self) -> str:
        return "legacy" if self._data.get("learning_mode") == "legacy" else "exploration"

    @learning_mode.setter
    def learning_mode(self, value: str) -> None:
        if value in {"legacy", "exploration"}:
            self._data["learning_mode"] = value

    @property
    def study_gate_enabled(self) -> bool:
        return self.learning_mode == "exploration" and self.study_gate_preference

    @property
    def study_gate_preference(self) -> bool:
        return bool(self._data.get("study_gate_enabled", False))

    @study_gate_enabled.setter
    def study_gate_enabled(self, value: bool) -> None:
        self._data["study_gate_enabled"] = bool(value)

    @property
    def base_minutes(self) -> int:
        return max(0, min(240, int(self._data.get("base_minutes", 60))))

    @base_minutes.setter
    def base_minutes(self, value: int) -> None:
        self._data["base_minutes"] = max(0, min(240, int(value)))

    @property
    def family_audio_guard(self) -> bool:
        return bool(self._data.get("family_audio_guard", True))

    @family_audio_guard.setter
    def family_audio_guard(self, value: bool) -> None:
        self._data["family_audio_guard"] = bool(value)

    @property
    def family_schedule_enabled(self) -> bool:
        return bool(self._data.get("family_schedule_enabled", False))

    @family_schedule_enabled.setter
    def family_schedule_enabled(self, value: bool) -> None:
        self._data["family_schedule_enabled"] = bool(value)

    @property
    def family_weekday_minutes(self) -> int:
        return max(0, min(480, int(self._data.get("family_weekday_minutes", 60))))

    @family_weekday_minutes.setter
    def family_weekday_minutes(self, value: int) -> None:
        self._data["family_weekday_minutes"] = max(0, min(480, int(value)))

    @property
    def family_weekend_minutes(self) -> int:
        return max(0, min(480, int(self._data.get("family_weekend_minutes", 120))))

    @family_weekend_minutes.setter
    def family_weekend_minutes(self, value: int) -> None:
        self._data["family_weekend_minutes"] = max(0, min(480, int(value)))

    @property
    def family_extra_minutes(self) -> int:
        return max(0, min(240, int(self._data.get("family_extra_minutes", 40))))

    @family_extra_minutes.setter
    def family_extra_minutes(self, value: int) -> None:
        self._data["family_extra_minutes"] = max(0, min(240, int(value)))

    def exploration_base_minutes(self, day: date | None = None) -> int:
        if not self.family_schedule_enabled:
            return self.base_minutes
        today = day or date.today()
        reference = (self.family_weekend_minutes if today.weekday() >= 5
                     else self.family_weekday_minutes)
        return min(480, reference + self.family_extra_minutes)

    @property
    def exploration_reward_minutes(self) -> int:
        return max(0, min(10, int(self._data.get("exploration_reward_minutes", 10))))

    @exploration_reward_minutes.setter
    def exploration_reward_minutes(self, value: int) -> None:
        self._data["exploration_reward_minutes"] = max(0, min(10, int(value)))
