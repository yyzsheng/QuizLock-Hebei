"""QuizLock 河北初中学习闯关版入口。"""
from __future__ import annotations

import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QLockFile, QTimer, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from admin_panel import AdminPanel, prompt_admin_password
from config import APP_DATA_DIR, Config
from family_audio_guard import GuardHost, child_console_active, foreground_process_name, secure_desktop_active, lock_reason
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
        foreground: Callable[[], str] = foreground_process_name,
        secure_desktop: Callable[[], bool] = secure_desktop_active,
        session_active: Callable[[], bool] | None = None,
    ) -> None:
        self._config = config
        self._records = records
        self._lock_screen = lock_screen
        self._timer_widget = timer_widget
        self._tray = tray
        self._foreground = foreground
        self._secure_desktop = secure_desktop
        self._session_active = session_active or (
            child_console_active if sys.platform == "win32" and foreground is foreground_process_name
            else lambda: True)
        self._locked = False
        self._day = date.today()
        self._watchdog_last_check = time.monotonic()
        self._watchdog_last_raise = 0.0
        self._watchdog_external = False
        self.refresh_settings()

        self._timer_widget.time_expired.connect(self._on_time_expired)
        self._timer_widget.tick.connect(self._on_tick)
        self._lock_screen.unlocked.connect(self._on_unlocked)
        self._lock_screen.question_reward_changed.connect(
            self._timer_widget.set_current_question_reward
        )
        self._lock_screen.budget_changed.connect(self.refresh_settings)
        self._lock_screen.settings_changed.connect(self.refresh_settings)
        self._calendar_timer = QTimer(self._lock_screen)
        self._calendar_timer.timeout.connect(self._check_day)
        self._calendar_timer.start(1000)

    def _check_day(self) -> None:
        if date.today() != self._day:
            self._day = date.today()
            self._timer_widget.reset_clock()
            self.refresh_settings()
            if self._locked and (self._config.study_gate_enabled or self._config.learning_mode == "legacy"):
                self._lock_screen.show_lock()
            elif self._locked and self._config.learning_mode == "exploration":
                self._lock_screen._exploration.reset()
        self._check_counting_health()

    def _check_counting_health(self) -> None:
        """Keep charging for real desktop use even if the lock window loses focus."""
        now = time.monotonic()
        elapsed = max(0, int(now - self._watchdog_last_check))
        if elapsed:
            self._watchdog_last_check = now if elapsed > 3 else self._watchdog_last_check + elapsed
            elapsed = min(elapsed, 3)  # Waking from sleep must not charge the whole sleep.
        if not self._locked:
            # Retry a failed restore or a device that was unplugged at unlock.
            audio = getattr(self._lock_screen, "_audio_mute", None)
            if audio is not None:
                audio.restore()
            if self._config.study_gate_enabled and not self._records.study_gate.satisfied:
                self.lock_now()
                return
            if self._records.remaining_seconds <= 0:
                self.lock_now()
                return
            if not self._timer_widget.is_counting:
                _write_startup_log("娱乐计时器意外停止，已自动恢复")
                self._timer_widget.resume()
            return
        audio_mute = getattr(self._lock_screen, "_audio_mute", None)
        if audio_mute is not None:
            if not self._session_active():
                audio_mute.restore()
                return
            audio_mute.mute_for_lock()
        try:
            foreground = self._foreground().casefold()
            secure = self._secure_desktop()
        except Exception as exc:
            _write_startup_log(f"桌面计时检查失败：{exc!r}")
            return
        external = bool(foreground) and foreground not in {
            "quizlock-hebei.exe", "lockapp.exe", "logonui.exe", "wpcmon.exe"
        } and not secure
        if external and elapsed and self._records.remaining_seconds > 0:
            self._records.consume_screen_seconds(elapsed)
            self._timer_widget.set_daily_used(self._records.used_seconds)
            self._timer_widget.set_remaining(self._records.remaining_seconds)
        if external and not self._watchdog_external:
            _write_startup_log(f"学习页面失焦，前台程序={foreground}，开始计入娱乐时间")
        self._watchdog_external = external
        if external and now - self._watchdog_last_raise >= 3:
            self._watchdog_last_raise = now
            if not self._lock_screen.isVisible():
                self._lock_screen.showFullScreen()
            self._lock_screen.raise_()
            self._lock_screen.activateWindow()

    @property
    def is_locked(self) -> bool:
        return self._locked

    def refresh_settings(self) -> None:
        exploring = self._config.learning_mode == "exploration"
        if exploring:
            self._records.ensure_exploration_budget(
                self._config.exploration_base_minutes(),
                allow_increase=self._config.family_schedule_enabled,
            )
        effective_base = self._records.summary().get("base_limit_minutes")
        effective_base = self._config.exploration_base_minutes() if effective_base is None else effective_base
        budget = effective_base + self._config.exploration_reward_minutes if exploring else self._config.daily_screen_minutes
        self._timer_widget.set_budget(budget * 60)
        self._timer_widget.set_daily_used(self._records.used_seconds)
        self._timer_widget.set_remaining(self._records.remaining_seconds)
        reward = self._config.exploration_reward_minutes if exploring else self._config.reward_minutes
        self._timer_widget.set_current_question_reward(reward, "exploration" if exploring else "paper")

    def start(self) -> None:
        self.refresh_settings()
        self._timer_widget.start()
        if self._config.study_gate_enabled and not self._records.study_gate.satisfied:
            self.lock_now()
        elif self._config.lock_on_startup or self._records.remaining_seconds <= 0:
            QTimer.singleShot(600, self.lock_now)

    def lock_now(self) -> None:
        if self._locked:
            return
        self._locked = True
        self._watchdog_last_check = time.monotonic()
        self._timer_widget.pause()
        self._tray.setIcon(_make_tray_icon(locked=True))
        self._tray.setToolTip("QuizLock 学习闯关版 — 已锁定")
        cap_reached = (
            self._records.available_award_minutes(self._config.daily_screen_minutes) <= 0
        )
        self._lock_screen.show_lock(cap_reached)
        _write_startup_log("学习页面已锁定，必做练习=" + str(self._config.study_gate_enabled))

    def _on_time_expired(self) -> None:
        self._tray.showMessage(
            APP_NAME,
            "约定的电脑时间已用完，请保存并收尾。可以在学习页面继续探索。" if self._config.learning_mode == "exploration"
            else "本轮时间已用完，可以进入综合试卷。",
            QSystemTrayIcon.MessageIcon.Warning,
            4000,
        )
        self.lock_now()

    def _on_tick(self, remaining: int) -> None:
        self._check_day()
        if self._locked or not self._timer_widget.last_elapsed_seconds:
            return
        if not self._session_active() or lock_reason(self._secure_desktop(), self._foreground()):
            self._timer_widget.set_remaining(self._records.remaining_seconds)
            return
        self._records.consume_screen_seconds(self._timer_widget.last_elapsed_seconds)
        remaining = self._records.remaining_seconds
        self._timer_widget.set_remaining(remaining)
        self._timer_widget.set_daily_used(self._records.used_seconds)
        hours, remainder = divmod(remaining, 3600)
        minutes, seconds = divmod(remainder, 60)
        self._tray.setToolTip(
            f"QuizLock 学习闯关版 — 本轮剩余 {hours:02d}:{minutes:02d}:{seconds:02d}"
        )
        if remaining <= 300 < remaining + self._timer_widget.last_elapsed_seconds:
            self._tray.showMessage(
                APP_NAME,
                "本轮还剩5分钟，请保存正在进行的内容。",
                QSystemTrayIcon.MessageIcon.Information,
                4000,
            )

    def _on_unlocked(self, requested_minutes: int) -> None:
        if self._config.study_gate_enabled:
            if requested_minutes == -1:
                self._records.study_gate.approve_parent()
            elif not self._records.study_gate.satisfied:
                self._locked = True
                self._timer_widget.pause()
                self._lock_screen.show_lock()
                return
        if requested_minutes == -1:
            actual = self._records.parent_grant_minutes(self._config.reward_minutes)
            message = f"家长已临时放行 {actual} 分钟。"
        elif self._config.learning_mode == "legacy" and requested_minutes > 0:
            actual = self._records.award_minutes(
                requested_minutes, self._config.daily_screen_minutes
            )
            message = f"试卷达标，获得 {actual} 分钟电脑时间。"
        else:
            actual = 0
            message = "继续使用约定的电脑时间。"

        if self._records.remaining_seconds <= 0:
            self._locked = True
            self._lock_screen.show_lock(cap_reached=True)
            return

        self._locked = False
        self._watchdog_last_check = time.monotonic()
        self._watchdog_external = False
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
        if self._config.uses_default_password:
            from PyQt6.QtWidgets import QInputDialog, QLineEdit
            while True:
                password, ok = QInputDialog.getText(
                    None, "家长首次设置", "请家长设置专用密码（至少6位，请勿使用旧的初始密码）",
                    QLineEdit.EchoMode.Password)
                if not ok:
                    raise ValueError("家长设置已取消，QuizLock 尚未启动。")
                if len(password) < 6 or self._config.verify_password(password):
                    QMessageBox.warning(None, APP_NAME, "请换一个至少6位的新密码。")
                    continue
                confirmed, ok = QInputDialog.getText(
                    None, "确认密码", "请再次输入新密码", QLineEdit.EchoMode.Password)
                if ok and confirmed == password:
                    self._config.set_password(password)
                    self._config.save()
                    break
                QMessageBox.warning(None, APP_NAME, "两次输入不一致，请重新设置。")
        self._lock_screen = LockScreen(self._config, self._records)
        self._lock_screen._audio_mute.restore()
        self._timer_widget = TimerWidget()
        self._tray = self._build_tray()
        self._manager = ScreenTimeManager(
            self._config,
            self._records,
            self._lock_screen,
            self._timer_widget,
            self._tray,
        )
        self._audio_guard = GuardHost("embedded")
        self._sync_audio_guard()
        self._app.aboutToQuit.connect(self._cleanup)
        self._lock_screen.settings_changed.connect(self._apply_startup)
        try:
            apply_startup_setting(self._config.start_with_windows)
        except OSError:
            pass

    def _build_tray(self) -> QSystemTrayIcon:
        tray = QSystemTrayIcon(_make_tray_icon(), self._app)
        tray.setToolTip("QuizLock 学习闯关版")
        menu = QMenu()
        lock_action = menu.addAction("打开学习页面 / 暂停娱乐计时")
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
        self._audio_guard.stop()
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
        accepted = dialog.exec()
        self._manager.refresh_settings()
        if accepted:
            self._sync_audio_guard()
            try:
                apply_startup_setting(self._config.start_with_windows)
            except OSError as exc:
                QMessageBox.warning(None, APP_NAME, f"无法更新开机启动设置：{exc}")
            if dialog.lock_now_requested:
                self._manager.lock_now()

    def _sync_audio_guard(self) -> None:
        if sys.platform == "win32" and self._config.family_audio_guard:
            self._audio_guard.start()
        else:
            self._audio_guard.stop()

    def _apply_startup(self) -> None:
        self._sync_audio_guard()
        try:
            apply_startup_setting(self._config.start_with_windows)
        except OSError as exc:
            QMessageBox.warning(self._lock_screen, APP_NAME, f"无法更新开机启动设置：{exc}")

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
    if "--family-audio-guard" in sys.argv:
        from family_audio_guard import run
        raise SystemExit(run())
    if "--self-check" in sys.argv:
        from self_check import run
        position = sys.argv.index("--self-check")
        if position + 1 >= len(sys.argv):
            raise SystemExit("--self-check requires an output directory")
        raise SystemExit(run(sys.argv[position + 1]))
    startup_launch = STARTUP_FLAG in sys.argv
    mode = "Windows开机启动" if startup_launch else "手动启动"
    _write_startup_log(f"进程已启动：{mode}")

    qt_args = [arg for arg in sys.argv if arg != STARTUP_FLAG]
    app = QApplication(qt_args)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    instance_lock = QLockFile(str(APP_DATA_DIR / "running.lock"))
    instance_lock.setStaleLockTime(0)
    if not instance_lock.tryLock(0):
        if not startup_launch:
            QMessageBox.information(None, APP_NAME, "QuizLock 已在运行，请使用右下角的 Q 图标。")
        return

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
                QMessageBox.critical(None, APP_NAME, f"程序初始化失败，请家长检查备份和目录权限。{exc}")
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
