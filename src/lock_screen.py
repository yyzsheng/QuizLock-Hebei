"""覆盖所有显示器的中文学习闯关锁屏。"""
from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QLinearGradient, QPainter
from PyQt6.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

from admin_panel import AdminPanel, prompt_admin_password
from audio_control import SharedAudioMute as SystemAudioMute
from config import APP_DATA_DIR, Config
import keyboard_hook
from quiz_engine import QuizEngine
from records import LearningRecords
from exploration_engine import ExplorationEngine
from study_gate_widget import StudyGateWidget


class LockScreen(QWidget):
    # 正数＝闯关奖励；-1＝家长临时放行。
    unlocked = pyqtSignal(int)
    question_reward_changed = pyqtSignal(int, str)
    budget_changed = pyqtSignal()
    settings_changed = pyqtSignal()

    def __init__(
        self,
        config: Config,
        records: LearningRecords,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._records = records
        self._audio_mute = SystemAudioMute(APP_DATA_DIR)
        self._secondary_blockers: list[QWidget] = []
        self._setup_window()
        self._setup_ui()

    def _setup_window(self) -> None:
        self.setWindowTitle("QuizLock 学习闯关版")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        primary = QApplication.primaryScreen()
        if primary is not None:
            self.setGeometry(primary.geometry())

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        # 尽量把屏幕高度留给试卷滚动区域，小屏幕也能同时看到更多题目。
        root.setContentsMargins(0, 10, 0, 10)
        root.setSpacing(2)

        self._header = QLabel("学习闯关时间")
        self._header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._header.setStyleSheet("color:white; font-size:25px; font-weight:bold;")
        root.addWidget(self._header)

        self._subtitle = QLabel()
        self._subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._subtitle.setWordWrap(True)
        self._subtitle.setStyleSheet("color:#CBD5E1; font-size:13px; margin:0 20px 4px 20px;")
        root.addWidget(self._subtitle)

        admin_button = QPushButton("家长入口")
        admin_button.setFixedWidth(180)
        admin_button.setStyleSheet(
            "QPushButton { background:rgba(255,255,255,0.12); color:white; "
            "border:1px solid rgba(255,255,255,0.35); border-radius:8px; "
            "padding:5px 12px; font-size:12px; }"
            "QPushButton:hover { background:rgba(120,170,255,0.35); }"
        )
        admin_button.clicked.connect(self._on_admin_access)
        root.addWidget(admin_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        root.addSpacing(2)

        self._quiz = QuizEngine(self._config, self._records, self)
        self._quiz.setMaximumWidth(1600)
        self._quiz.quiz_passed.connect(self._on_quiz_passed)
        self._quiz.question_reward_changed.connect(self.question_reward_changed)
        self._exploration = ExplorationEngine(self._config, self._records, self)
        self._exploration.leave_requested.connect(self._leave_exploration)
        self._exploration.records_changed.connect(self.budget_changed)
        self._study_gate = StudyGateWidget(self._records, self)
        self._study_gate.leave_requested.connect(self._leave_exploration)
        self._study_gate.explore_requested.connect(self._open_exploration)

        from PyQt6.QtWidgets import QHBoxLayout
        quiz_row = QHBoxLayout()
        quiz_row.setContentsMargins(24, 0, 24, 0)
        quiz_row.addStretch(1)
        from PyQt6.QtWidgets import QStackedWidget
        self._stack = QStackedWidget()
        self._stack.addWidget(self._quiz)
        self._stack.addWidget(self._exploration)
        self._stack.addWidget(self._study_gate)
        quiz_row.addWidget(self._stack, 12)
        quiz_row.addStretch(1)
        root.addLayout(quiz_row, 1)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        gradient = QLinearGradient(0, 0, 0, self.height())
        gradient.setColorAt(0.0, QColor(12, 24, 48))
        gradient.setColorAt(0.6, QColor(35, 25, 72))
        gradient.setColorAt(1.0, QColor(22, 12, 48))
        painter.fillRect(self.rect(), gradient)

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        event.accept()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        event.ignore()

    def _clear_secondary_blockers(self) -> None:
        for blocker in self._secondary_blockers:
            blocker.hide()
            blocker.deleteLater()
        self._secondary_blockers.clear()

    def _show_secondary_blockers(self) -> None:
        self._clear_secondary_blockers()
        primary = QApplication.primaryScreen()
        for screen in QApplication.screens():
            if screen == primary:
                continue
            blocker = QWidget()
            blocker.setWindowTitle("QuizLock 学习闯关版")
            blocker.setWindowFlags(
                Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.Tool
            )
            blocker.setStyleSheet("background-color:rgb(12,24,48);")
            blocker.setGeometry(screen.geometry())
            blocker.show()
            blocker.raise_()
            self._secondary_blockers.append(blocker)

    def show_lock(self, cap_reached: Optional[bool] = None) -> None:
        if self._config.study_gate_enabled:
            self._header.setText("QuizLock · 今日必做练习")
            self._subtitle.setText("英语8题＋数学8题，全部做完且独立答对至少8题后可使用桌面；不足8题可补做同类题。")
            self._stack.setCurrentWidget(self._study_gate)
            self._study_gate.reset()
        elif self._config.learning_mode == "exploration":
            self._header.setText("QuizLock · 探索时间")
            self._subtitle.setText("你可以选择探索，也可以先用约定的娱乐时间。这里的学习不消耗娱乐额度。")
            self._stack.setCurrentWidget(self._exploration)
            self._exploration.reset()
            self._exploration.show()
        else:
            self._stack.setCurrentWidget(self._quiz)
            self._show_legacy_content(cap_reached)

        self._audio_mute.mute_for_lock()
        keyboard_hook.lock()
        self._show_secondary_blockers()
        primary = QApplication.primaryScreen()
        if primary is not None:
            self.setGeometry(primary.geometry())
        self.showFullScreen()
        self.raise_()
        self.activateWindow()

    def _show_legacy_content(self, cap_reached: Optional[bool]) -> None:
        if cap_reached is None:
            cap_reached = (
                self._records.available_award_minutes(self._config.daily_screen_minutes) <= 0
            )
        if cap_reached:
            self._header.setText("今日使用时间已经用完")
            self._subtitle.setText(
                f"今天已经获得了 {self._config.daily_screen_minutes} 分钟。"
                "达到家长设置的每日上限后，只有家长可以临时放行。"
            )
            self._quiz.hide()
        else:
            self._header.setText("综合测试时间")
            self._subtitle.setText(
                f"完成整张 {self._config.challenge_questions} 题试卷且正确率达到 "
                f"{self._config.minimum_accuracy}%，可获得 {self._config.reward_minutes} 分钟电脑时间。"
                "答题时不显示对错，交卷后统一判分并查看解析。锁屏期间电脑声音会静音。"
            )
            self._quiz.reset()
            self._quiz.show()


    def _open_exploration(self):
        if self._config.learning_mode == "exploration" and self._records.study_gate.satisfied:
            self._header.setText("QuizLock · 探索时间")
            self._subtitle.setText("今天的必做练习已放行，可以自由探索。")
            self._stack.setCurrentWidget(self._exploration)
            self._exploration.reset()

    def _leave_exploration(self) -> None:
        if self._config.study_gate_enabled and not self._records.study_gate.satisfied:
            return
        if self._records.remaining_seconds > 0:
            self._on_quiz_passed(0)

    def _on_quiz_passed(self, minutes: int) -> None:
        if self._config.study_gate_enabled and not self._records.study_gate.satisfied and minutes != -1:
            return
        self._exploration.pause_session()
        self._audio_mute.restore()
        keyboard_hook.unlock()
        self.hide()
        self._clear_secondary_blockers()
        self.unlocked.emit(minutes)

    def _on_admin_access(self) -> None:
        if not prompt_admin_password(self._config, self):
            return
        dialog = AdminPanel(self._config, self._records, self)
        dialog.exec()
        self.settings_changed.emit()
        reply = QMessageBox.question(
            self,
            "家长临时放行",
            f"是否使用家长权限临时放行 {self._config.reward_minutes} 分钟？\n"
            "必做模式下同时批准今天使用电脑。若只想批准且不加时间，请在设置中点击“批准今日使用”。\n选择“否”返回学习页面。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._on_quiz_passed(-1)
        else:
            self.show_lock()

    def restore_audio(self) -> None:
        """程序正常退出时确保恢复锁屏前的声音状态。"""
        self._audio_mute.restore()
        self._exploration.pause_session()
        keyboard_hook.unlock()
