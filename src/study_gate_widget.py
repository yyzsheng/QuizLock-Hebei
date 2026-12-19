"""Chinese rule card and answer entry for the daily learning prerequisite."""
import os
import time
from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtWidgets import (QApplication, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QVBoxLayout, QWidget)
from study_gate import TOPICS, SUBJECTS, PASS_COUNT


class StudyGateWidget(QWidget):
    leave_requested = pyqtSignal()
    explore_requested = pyqtSignal()

    def __init__(self, records, parent=None):
        super().__init__(parent)
        self.records = records
        self.gate = records.study_gate
        self.day = ""
        self.paused = False
        self._previous_tick = None
        self.setObjectName("studyGate")
        self.setStyleSheet("""
            QWidget#studyGate, QWidget#gateBody { background:#F5F8FC; border-radius:12px; }
            QLabel { color:#17324D; font-size:17px; background:transparent; }
            QLabel[heading="true"] { font-size:27px; font-weight:bold; }
            QPushButton { background:#245CC5; color:white; border:0; border-radius:8px;
                          padding:12px 18px; font-size:17px; }
            QPushButton:disabled { background:#A7B4C9; }
            QLineEdit { color:#14294A; background:white; border:1px solid #AABBD2;
                        border-radius:8px; padding:12px; font-size:23px; }
            QScrollArea { border:0; background:transparent; }
        """)
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.body = QWidget()
        self.body.setObjectName("gateBody")
        self.layout = QVBoxLayout(self.body)
        self.layout.setContentsMargins(28, 18, 28, 18)
        self.layout.setSpacing(16)
        scroll.setWidget(self.body)
        outer.addWidget(scroll)
        self.reset()
        self._study_timer = QTimer(self)
        self._study_timer.setInterval(1000)
        self._study_timer.timeout.connect(self._tick)
        self._study_timer.start()

    def _eligible(self):
        if (self.paused or not self.isVisible() or not self.window().isActiveWindow()
                or QApplication.activeModalWidget() is not None):
            return False
        if os.name == "nt":
            from family_audio_guard import child_console_active, secure_desktop_active
            if not child_console_active() or secure_desktop_active():
                return False
        return True

    def _tick(self):
        now = time.monotonic()
        row = self.gate.state
        if row["date"] != self.day:
            self.reset()
            return
        q = row.get("current")
        eligible = self._eligible() and q is not None and not self.gate.satisfied
        key = (self.day, q["subject"]) if eligible else None
        previous = self._previous_tick
        self._previous_tick = (now, key)
        if key and previous and previous[1] == key:
            self.gate.accrue(key[1], now - previous[0])
        self._update_time_label()

    def _update_time_label(self):
        parts = []
        for subject in SUBJECTS:
            passed, total, seconds = self.gate.subject_progress(subject)
            seconds = int(seconds)
            parts.append(f"{subject}：已做{passed}/{total}题 · 用时{seconds//60:02d}:{seconds%60:02d}")
        self.time_label.setText("　｜　".join(parts))

    def hideEvent(self, event):
        self._previous_tick = None
        self.gate.flush()
        super().hideEvent(event)

    def showEvent(self, event):
        self._previous_tick = None
        super().showEvent(event)

    def label(self, text, heading=False):
        widget = QLabel(text)
        widget.setTextFormat(Qt.TextFormat.PlainText)
        widget.setWordWrap(True)
        widget.setProperty("heading", heading)
        self.layout.addWidget(widget)
        return widget

    def button(self, text, action):
        widget = QPushButton(text)
        widget.clicked.connect(action)
        self.layout.addWidget(widget)
        return widget

    def reset(self):
        self._previous_tick = None
        self.gate.flush()
        row = self.gate.state
        if self.day != row["date"]:
            self.paused = False
            self.day = row["date"]
        while self.layout.count():
            item = self.layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.label("先完成今天的小练习，再使用电脑", True)
        slots = row.get("slots", [])
        submitted = sum(s["submitted"] for s in slots)
        scored = sum(s["scored"] for s in slots)
        self.label(f"已做 {submitted}/16 题 · 独立答对 {scored} 题（达标需 {PASS_COUNT} 题）· 进度自动保存")
        self.time_label = self.label("")
        self._update_time_label()
        remaining = self.records.remaining_seconds
        self.label(f"QuizLock 今日剩余 {remaining // 60} 分 {remaining % 60} 秒；Windows家庭额度先到时仍会限制使用。")
        if self.gate.satisfied:
            self.label("家长已批准今天使用电脑。" if row.get("parent_approved") else
                       f"今天16题已做完，独立答对至少{PASS_COUNT}题。答题记录已保存。")
            remaining = self.records.remaining_seconds
            self.label(f"QuizLock 今日剩余 {remaining // 60} 分 {remaining % 60} 秒。通过练习不会增加额度；Windows家庭限制仍然生效。")
            if row.get("completed_at") and row.get("feedback"):
                self.label(row["feedback"])
            self.button("开始自由探索", self.explore_requested.emit)
            button = self.button("进入电脑，开始使用剩余时间", self.leave_requested.emit)
            button.setEnabled(remaining > 0)
            if remaining <= 0:
                self.label("当前没有剩余时间，可以自由探索或离开屏幕休息。")
        elif self.paused:
            self.label("先离开屏幕休息一会儿", True)
            self.label("通过的项目已经保存。不会的地方可以请家长一起看，休息不会扣除已有进度。\n当前不会开放视频、游戏或其他桌面程序；可以正常用 Ctrl＋Alt＋Delete 注销或关机。")
            self.button("回来后继续这项练习", self.resume)
        elif row.get("current"):
            q = row["current"]
            self.label(f"{q['subject']} · {q['title']}", True)
            self.label(q["question"])
            if row.get("feedback"):
                self.label(row["feedback"])
            if row.get("awaiting_next"):
                self.button("继续下一题", self.retry)
            else:
                self.answer = QLineEdit()
                self.answer.setMaxLength(100)
                self.answer.setPlaceholderText("英语填单词，数学填数值")
                self.layout.addWidget(self.answer)
                self.submit_button = self.button("提交答案", self.submit)
                self.submit_button.setEnabled(False)
                self.answer.textChanged.connect(lambda text: self.submit_button.setEnabled(bool(text.strip())))
                self.answer.returnPressed.connect(self.submit)
                self.button("还不会，看看方法提示", self.hint)
                self.answer.setFocus()
            self.button("保存进度，先离开屏幕休息", self.pause)
        else:
            self.label("今天需要学习什么？", True)
            self.label("英语8题：比较级、一般过去时、一般现在时、时间介词各2题。\n数学8题：方程、三角形、一次函数、勾股定理各2题。")
            self.label("怎样才可以使用电脑？", True)
            self.label("16题全部提交后，独立答对至少8题才能进入电脑。答错或看提示的题不计分；不足8题时补做同类新题。没有最低学习时长。每天只需完成一次，通过不增加电脑时间。")
            for subject in ("英语", "数学"):
                count = sum(s["subject"] == subject and not s["submitted"] for s in slots)
                if count:
                    self.button(f"做{subject} · 初始题还剩{count}题", lambda checked=False, s=subject: self.start(s))
                elif submitted == 16 and scored < PASS_COUNT and any(s["subject"] == subject and not s["scored"] for s in slots):
                    self.button(f"补做{subject}同类题", lambda checked=False, s=subject: self.start(s))
            self.button("暂时不开始，离开屏幕休息", self.pause)
        self.layout.addStretch()

    def start(self, subject):
        self.gate.start(subject)
        self.reset()

    def hint(self):
        self.gate.hint()
        self.reset()

    def submit(self):
        self.gate.submit(self.answer.text())
        self.reset()

    def retry(self):
        self.gate.retry()
        self.reset()

    def pause(self):
        self.paused = True
        self.reset()

    def resume(self):
        self.paused = False
        self.reset()
