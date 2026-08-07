"""QuizLock 河北初中学习闯关版入口。"""
from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from admin_panel import AdminPanel, prompt_admin_password
from config import APP_DATA_DIR, Config, DEFAULT_ADMIN_PASSWORD
from lock_screen import LockScreen
from records import LearningRecords
from timer_widget import TimerWidget


APP_NAME = "QuizLock学习闯关版"
APP_STARTUP_NAME = "QuizLockHebei"
STARTUP_FLAG = "--windows-startup"
STARTUP_LOG = APP_DATA_DIR / "startup.log"


def _write_startup_log(message: str) -> None:
    """记录开机启动过程，便于家长在重启后判断程序是否被 Windows 调用。"""
    try:
        APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with STARTUP_LOG.open("a", encoding="utf-8") as fh:
            fh.write(f"{timestamp} {message}\n")
    except OSError:
        pass


def _startup_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" {STARTUP_FLAG}'
    script_path = Path(__file__).resolve()
    return f'"{sys.executable}" "{script_path}" {STARTUP_FLAG}'


def apply_startup_setting(enabled: bool) -> None:
    if sys.platform != "win32":
        return
    import winreg

    run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_STARTUP_NAME, 0, winreg.REG_SZ, _startup_command())
        else:
            try:
                winreg.DeleteValue(key, APP_STARTUP_NAME)
            except FileNotFoundError:
                pass


def _make_tray_icon(locked: bool = False) -> QIcon:
    size = 32
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#EF4444") if locked else QColor("#3B82F6"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(2, 2, size - 4, size - 4)
    painter.setPen(QColor("white"))
    painter.setFont(QFont("Arial", 14, QFont.Weight.Bold))
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "Q")
    painter.end()
    return QIcon(pixmap)


class ScreenTimeManager:
    def __init__(
        self,
        config: Config,
        records: LearningRecords,
        lock_screen: LockScreen,
        timer_widget: TimerWidget,
        tray: QSystemTrayIcon,
    ) -> None:
        self._config = config
        self._records = records
        self._lock_screen = lock_screen
        self._timer_widget = timer_widget
        self._tray = tray
        self._locked = False
        self.refresh_settings()

        self._timer_widget.time_expired.connect(self._on_time_expired)
        self._timer_widget.tick.connect(self._on_tick)
        self._lock_screen.unlocked.connect(self._on_unlocked)
        self._lock_screen.question_reward_changed.connect(
            self._timer_widget.set_current_question_reward
        )

    @property
    def is_locked(self) -> bool:
        return self._locked

    def refresh_settings(self) -> None:
        self._timer_widget.set_budget(self._config.daily_screen_minutes * 60)
        self._timer_widget.set_daily_used(self._records.used_seconds)
        self._timer_widget.set_remaining(self._records.remaining_seconds)
        self._timer_widget.set_current_question_reward(self._config.reward_minutes)

    def start(self) -> None:
        self.refresh_settings()
        self._timer_widget.start()
        if self._config.lock_on_startup or self._records.remaining_seconds <= 0:
            QTimer.singleShot(600, self.lock_now)

    def lock_now(self) -> None:
        if self._locked:
            return
        self._locked = True
        self._timer_widget.pause()
        self._tray.setIcon(_make_tray_icon(locked=True))
        self._tray.setToolTip("QuizLock 学习闯关版 — 已锁定")
        cap_reached = (
            self._records.available_award_minutes(self._config.daily_screen_minutes) <= 0
        )
        self._lock_screen.show_lock(cap_reached)

    def _on_time_expired(self) -> None:
        self._tray.showMessage(
            APP_NAME,
            "本轮时间已用完，请完成一张数学、英语和四大名著综合试卷。",
            QSystemTrayIcon.MessageIcon.Warning,
            4000,
        )
        self.lock_now()

    def _on_tick(self, remaining: int) -> None:
        self._records.consume_screen_seconds(1)
        self._timer_widget.set_daily_used(self._records.used_seconds)
        hours, remainder = divmod(remaining, 3600)
        minutes, seconds = divmod(remainder, 60)
        self._tray.setToolTip(
            f"QuizLock 学习闯关版 — 本轮剩余 {hours:02d}:{minutes:02d}:{seconds:02d}"
        )
        if remaining == 300:
            self._tray.showMessage(
                APP_NAME,
                "本轮还剩5分钟，请保存正在进行的内容。",
                QSystemTrayIcon.MessageIcon.Information,
                4000,
            )

    def _on_unlocked(self, requested_minutes: int) -> None:
        if requested_minutes == -1:
            actual = self._records.parent_grant_minutes(self._config.reward_minutes)
            message = f"家长已临时放行 {actual} 分钟。"
        else:
            actual = self._records.award_minutes(
                requested_minutes, self._config.daily_screen_minutes
            )
            message = f"试卷达标，获得 {actual} 分钟电脑时间。"

        if actual <= 0:
            self._locked = True
            self._lock_screen.show_lock(cap_reached=True)
            return

        self._locked = False
        self.refresh_settings()
        self._timer_widget.resume()
        self._tray.setIcon(_make_tray_icon())
        self._tray.setToolTip("QuizLock 学习闯关版 — 计时中")
        self._tray.showMessage(
            APP_NAME,
            message,
            QSystemTrayIcon.MessageIcon.Information,
            3500,
        )


class QuizLockApp:
    def __init__(self, app: QApplication) -> None:
        self._app = app
        self._app.setQuitOnLastWindowClosed(False)
        self._config = Config()
        self._records = LearningRecords()
        self._lock_screen = LockScreen(self._config, self._records)
        self._timer_widget = TimerWidget()
        self._tray = self._build_tray()
        self._manager = ScreenTimeManager(
            self._config,
            self._records,
            self._lock_screen,
            self._timer_widget,
            self._tray,
        )
        self._app.aboutToQuit.connect(self._cleanup)
        try:
            apply_startup_setting(self._config.start_with_windows)
        except OSError:
            pass

    def _build_tray(self) -> QSystemTrayIcon:
        tray = QSystemTrayIcon(_make_tray_icon(), self._app)
        tray.setToolTip("QuizLock 学习闯关版")
        menu = QMenu()
        lock_action = menu.addAction("立即进入综合测试")
        lock_action.triggered.connect(self._manager_lock_after_init)
        settings_action = menu.addAction("家长设置和学习报告")
        settings_action.triggered.connect(self._on_settings)
        menu.addSeparator()
        quit_action = menu.addAction("退出 QuizLock")
        quit_action.triggered.connect(self._on_quit)
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        return tray

    def _cleanup(self) -> None:
        self._lock_screen.restore_audio()
        self._records.flush(force=True)

    def _manager_lock_after_init(self) -> None:
        if hasattr(self, "_manager"):
            self._manager.lock_now()

    def _on_settings(self) -> None:
        if self._manager.is_locked:
            QMessageBox.warning(None, APP_NAME, "锁屏期间请点击“家长入口”进入设置。")
            return
        if not prompt_admin_password(self._config):
            return
        dialog = AdminPanel(self._config, self._records)
        if dialog.exec():
            self._manager.refresh_settings()
            try:
                apply_startup_setting(self._config.start_with_windows)
            except OSError as exc:
                QMessageBox.warning(None, APP_NAME, f"无法更新开机启动设置：{exc}")
            if dialog.lock_now_requested:
                self._manager.lock_now()

    def _on_quit(self) -> None:
        if self._manager.is_locked:
            QMessageBox.warning(None, APP_NAME, "锁屏期间不能退出，请使用家长入口。")
            return
        if not prompt_admin_password(self._config):
            return
        reply = QMessageBox.question(
            None,
            "退出 QuizLock",
            "确定退出吗？退出后将停止计时和锁屏管理。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._app.quit()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._on_settings()

    def _start_sequence(self) -> None:
        if self._config.uses_default_password:
            QMessageBox.warning(
                None,
                "请先记住家长密码",
                f"初始家长密码是：{DEFAULT_ADMIN_PASSWORD}\n\n"
                "请在“家长设置”中尽快更改。孩子账户必须是Windows标准账户，不能是管理员。",
            )
        self._manager.start()
        self._tray.showMessage(
            APP_NAME,
            "程序正在后台运行，可在右下角托盘找到蓝色Q图标。",
            QSystemTrayIcon.MessageIcon.Information,
            3500,
        )

    def start(self) -> None:
        QTimer.singleShot(0, self._start_sequence)


def main() -> None:
    startup_launch = STARTUP_FLAG in sys.argv
    mode = "Windows开机启动" if startup_launch else "手动启动"
    _write_startup_log(f"进程已启动：{mode}")

    qt_args = [arg for arg in sys.argv if arg != STARTUP_FLAG]
    app = QApplication(qt_args)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Microsoft YaHei UI", 10))

    # Windows 刚登录时 Explorer 和系统托盘可能还没准备好。旧版只检查一次就退出，
    # 开机模式现在最多等待 60 秒，并每秒重试一次。
    deadline = time.monotonic() + (60 if startup_launch else 10)
    quiz_lock: QuizLockApp | None = None

    def start_when_tray_ready() -> None:
        nonlocal quiz_lock
        if QSystemTrayIcon.isSystemTrayAvailable():
            _write_startup_log("系统托盘已就绪，学习管理开始运行")
            try:
                quiz_lock = QuizLockApp(app)
                quiz_lock.start()
            except Exception as exc:  # 启动阶段必须留下可供家长查看的错误记录。
                _write_startup_log(f"初始化失败：{exc!r}")
                if not startup_launch:
                    QMessageBox.critical(None, APP_NAME, f"程序初始化失败：{exc}")
                app.exit(1)
            return

        if time.monotonic() >= deadline:
            message = "等待Windows系统托盘超时，程序没有启动。"
            _write_startup_log(message)
            if not startup_launch:
                QMessageBox.critical(None, APP_NAME, message)
            app.exit(1)
            return

        QTimer.singleShot(1000, start_when_tray_ready)

    QTimer.singleShot(0, start_when_tray_ready)
    exit_code = app.exec()
    _write_startup_log(f"进程已退出，代码 {exit_code}")
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
