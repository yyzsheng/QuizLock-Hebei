"""右下角悬浮的每日与本轮倒计时。"""
from __future__ import annotations

from typing import Optional
import time

from PyQt6.QtCore import QPoint, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QVBoxLayout, QWidget


def _clock():
    import sys
    if sys.platform == "win32":
        import ctypes
        ticks = ctypes.c_ulonglong()
        if ctypes.windll.kernel32.QueryUnbiasedInterruptTime(ctypes.byref(ticks)):
            return ticks.value / 10_000_000
        raise ctypes.WinError()
    return time.monotonic()


class TimerWidget(QWidget):
    time_expired = pyqtSignal()
    tick = pyqtSignal(int)

    _MARGIN = 16
    _WIDTH = 350
    _HEIGHT = 58

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._remaining_seconds = 0
        self._daily_cap_seconds = 0
        self._daily_used_seconds = 0
        self._reward_minutes = 0
        self._running = False
        self._last_tick = _clock()
        self.last_elapsed_seconds = 1
        self._exploration = False
        self._setup_window()
        self._setup_ui()
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

    def _setup_window(self) -> None:
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(self._WIDTH, self._HEIGHT)
        self._reposition()

    def _reposition(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geometry = screen.availableGeometry()
        self.move(QPoint(
            geometry.right() - self._WIDTH - self._MARGIN,
            geometry.bottom() - self._HEIGHT - self._MARGIN,
        ))

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 6, 12, 6)
        root.setSpacing(2)
        first = QHBoxLayout()
        second = QHBoxLayout()
        self._cap_label = QLabel()
        self._used_label = QLabel()
        self._left_label = QLabel()
        self._reward_label = QLabel()
        first.addWidget(self._cap_label)
        first.addStretch()
        first.addWidget(self._used_label)
        second.addWidget(self._left_label)
        second.addStretch()
        second.addWidget(self._reward_label)
        root.addLayout(first)
        root.addLayout(second)
        font = QFont("Microsoft YaHei UI", 9, QFont.Weight.Bold)
        for label in (self._cap_label, self._used_label, self._left_label, self._reward_label):
            label.setFont(font)
            label.setStyleSheet("color:white;")
        self._reward_label.setStyleSheet("color:#CBE2FF;")
        self._refresh()

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(20, 25, 50, 220))
        painter.setPen(QPen(QColor(80, 120, 200, 180), 1))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 10, 10)

    @property
    def remaining_seconds(self) -> int:
        return self._remaining_seconds

    @property
    def is_counting(self) -> bool:
        return self._timer.isActive()

    def set_remaining(self, seconds: int) -> None:
        self._remaining_seconds = max(0, int(seconds))
        self._refresh()

    def set_budget(self, seconds: int) -> None:
        self._daily_cap_seconds = max(0, int(seconds))
        self._refresh()

    def set_daily_used(self, seconds: int) -> None:
        self._daily_used_seconds = max(0, int(seconds))
        self._refresh()

    def set_current_question_reward(self, minutes: int, difficulty: str = "") -> None:
        self._reward_minutes = max(0, int(minutes))
        self._exploration = difficulty == "exploration"
        self._refresh()

    def start(self) -> None:
        if not self._running:
            self._running = True
            self._last_tick = _clock()
            self._timer.start()
            self.show()

    def pause(self) -> None:
        self._timer.stop()

    def resume(self) -> None:
        if self._running:
            self._last_tick = _clock()
            self._timer.start()

    def stop(self) -> None:
        self._running = False
        self._timer.stop()

    def reset_clock(self):
        self._last_tick = _clock()
        self.last_elapsed_seconds = 0

    def _tick(self) -> None:
        if self._remaining_seconds <= 0:
            self._timer.stop()
            self.time_expired.emit()
            return
        elapsed = max(0, int(_clock() - self._last_tick))
        if not elapsed:
            return
        self._last_tick += elapsed
        self.last_elapsed_seconds = min(elapsed, self._remaining_seconds)
        self._remaining_seconds -= self.last_elapsed_seconds
        self._refresh()
        self.tick.emit(self._remaining_seconds)
        if self._remaining_seconds == 0:
            self._timer.stop()
            self.time_expired.emit()

    @staticmethod
    def _format(seconds: int) -> str:
        hours, remainder = divmod(max(0, seconds), 3600)
        minutes, secs = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def _refresh(self) -> None:
        self._cap_label.setText(f"今日上限 {self._format(self._daily_cap_seconds)}")
        self._used_label.setText(f"今日已用 {self._format(self._daily_used_seconds)}")
        self._left_label.setText(f"本轮剩余 {self._format(self._remaining_seconds)}")
        self._reward_label.setText(f"每日奖励 ≤{self._reward_minutes}分" if self._exploration else f"达标 +{self._reward_minutes}分钟")
        if self._remaining_seconds < 300:
            color = "#FF6B6B"
        elif self._remaining_seconds < 900:
            color = "#FFB454"
        else:
            color = "#66FFB5"
        self._left_label.setStyleSheet(f"color:{color};")
