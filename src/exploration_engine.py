"""短任务界面：选择、预测、操作、表达、检验；可暂停和恢复。"""
from copy import deepcopy
from datetime import date, timedelta
import random
import time

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QHBoxLayout, QLabel,
    QPushButton, QRadioButton, QScrollArea, QTextEdit, QVBoxLayout, QWidget)

from exploration_tasks import TASKS, TASK_BY_ID, REVIEW_QUESTIONS
from questions import QUESTIONS


class ExplorationEngine(QWidget):
    leave_requested = pyqtSignal()
    records_changed = pyqtSignal()

    def __init__(self, config, records, parent=None):
        super().__init__(parent)
        self.config, self.records = config, records
        self.session = None
        self._offset = 0
        self._last_time = time.monotonic()
        self.setObjectName("exploration")
        self.setStyleSheet("""
            QWidget#exploration { background:#F4F7FC; border-radius:14px; }
            QLabel { color:#24334B; font-size:15px; background:transparent; }
            QLabel[heading="true"] { font-size:25px; font-weight:700; color:#14294A; }
            QPushButton { background:#245CC5; color:white; border:0; border-radius:8px;
                          padding:10px 18px; font-size:15px; min-height:22px; }
            QPushButton:hover { background:#3974DE; }
            QPushButton:disabled { background:#95A3B8; }
            QPushButton[role="choice"] { background:white; color:#183659; border:1px solid #C5D4E8;
                                          text-align:left; padding:12px 20px; }
            QPushButton[role="choice"]:hover { background:#E9F1FF; border-color:#245CC5; }
            QPushButton[role="secondary"] { background:#E2EBF9; color:#204A86; }
            QTextEdit { background:white; color:#14294A; border:1px solid #C5D1E2;
                        border-radius:8px; padding:8px; font-size:15px; }
            QRadioButton, QCheckBox { color:#24334B; font-size:15px; padding:8px; }
            QComboBox { color:#24334B; background:white; padding:8px; font-size:14px; }
            QScrollArea { border:0; background:transparent; }
        """)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 12, 20, 12)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.body = QWidget()
        self.body.setObjectName("explorationBody")
        self.body.setStyleSheet("QWidget#explorationBody { background:transparent; }")
        self.layout = QVBoxLayout(self.body)
        self.layout.setSpacing(12)
        self.scroll.setWidget(self.body)
        outer.addWidget(self.scroll)
        self.reset()

    def _clear(self):
        if hasattr(self, "group"):
            self.group.deleteLater()
            del self.group
        while self.layout.count():
            item = self.layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        self.scroll.verticalScrollBar().setValue(0)

    def _label(self, text, heading=False):
        label = QLabel(text)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setProperty("heading", heading)
        self.layout.addWidget(label)
        return label

    def _button(self, text, callback):
        button = QPushButton(text)
        button.clicked.connect(callback)
        self.layout.addWidget(button)
        return button

    def reset(self):
        self._save_duration()
        self.session = None
        if self.config.learning_mode == "exploration":
            base = self.config.exploration_base_minutes()
            self.records.ensure_exploration_budget(
                base, allow_increase=self.config.family_schedule_enabled)
            # 完成记录与时间账本分别原子保存；中途退出时可安全补结算。
            for attempt in self.records.exploration_attempts:
                if attempt["status"] == "completed" and attempt.get("completed_on") == date.today().isoformat():
                    self.records.award_exploration(attempt["id"], base,
                                                   self.config.exploration_reward_minutes,
                                                   allow_increase=self.config.family_schedule_enabled)
                    break
        self._clear()
        self._label("今天，想试点什么？", True)
        summary = self.records.summary()
        effective_base = summary.get("base_limit_minutes")
        effective_base = self.config.exploration_base_minutes() if effective_base is None else effective_base
        self._label(f"基础娱乐 {effective_base} 分钟 · 学习奖励每天最多 {self.config.exploration_reward_minutes} 分钟一次\n"
                    "任务约10—15分钟。做错可以订正，已有时间不会减少。")
        remaining = self.records.remaining_seconds
        self.leave_button = self._button(f"先用约定的电脑时间（剩余 {remaining // 60} 分 {remaining % 60} 秒）", self.leave_requested.emit)
        self.leave_button.setProperty("role", "secondary")
        self.leave_button.setEnabled(remaining > 0)
        if not remaining:
            self._label("今日可用时间已用完。仍可在这里探索；需要额外时间请找家长。")
        monday = (date.today() - timedelta(days=date.today().weekday())).isoformat()
        days = {r.get("completed_on") for r in self.records.exploration_attempts
                if r.get("completed_on", "") >= monday}
        self._label(f"本周已探索 {len(days)} 天 / 建议5天。" +
                    ("今天可以休息，也可以自愿探索。" if date.today().weekday() >= 5 or len(days) >= 5
                     else "每天选择一个就够了，不用补打卡。"))
        if summary["exploration_reward_claimed"]:
            self._label("今日奖励已结算。继续探索不会增加电脑时间。")
        active = next((r for r in self.records.exploration_attempts if r["status"] == "active"), None)
        if active:
            self._button(f"继续上次：{active['title']}", lambda: self._resume(active["id"]))

        disliked = {r["task_id"] for r in self.records.exploration_attempts if r.get("rating") == "不想再做"}
        categories = ("表达创作", "数学应用", "现象探索")
        completed = {r["task_id"] for r in self.records.exploration_attempts if r["status"] != "active"}
        for category in categories:
            pool = [t for t in TASKS if t["category"] == category and t["id"] not in disliked]
            if not pool:
                self._label(f"{category}：已尊重你的“不想再做”，可先选其他方向。")
                continue
            pool.sort(key=lambda t: t["id"] in completed)
            item = pool[self._offset % len(pool)]
            suffix = " · 作品由家长确认" if item["creative"] else " · 可独立完成"
            card = self._button(f"{category}  /  {item['title']}\n{item['minutes']}{suffix}", lambda checked=False, t=item: self._start(t))
            card.setProperty("role", "choice")
        self._button("换一组选择", self._shuffle).setProperty("role", "secondary")
        self.subject = QComboBox()
        self.subject.addItems(["数学", "英语", "四大名著", "物理", "语文"])
        self.layout.addWidget(self.subject)
        self._button("选做两道课内题（按所选年级）", self._start_curriculum)
        self._label("课内题并非特定教材的完整同步课程；四大名著只在你选择时出现。")
        self.layout.addStretch()

    def _shuffle(self):
        self._offset += 1
        self.reset()

    def _start_curriculum(self):
        subject = self.subject.currentText()
        pool = [q for q in QUESTIONS[self.config.grade_band] if q["subject"] == subject
                and q.get("kind", "practice") == "practice"]
        if not pool:
            self._label("当前年级尚无该科题目，请换一个科目，或由家长导入题库。")
            return
        recent = [a for r in reversed(self.records.exploration_attempts[:3]) for a in r.get("answers", [])]
        weak = len(recent) >= 2 and all(not a["independent"] for a in recent[-2:])
        random.shuffle(pool)
        pool.sort(key=lambda q: (q["difficulty"] != ("easy" if weak else "moderate")))
        checks = deepcopy(pool[:2])
        for q in checks:
            if q["topic"].endswith("待细分"):
                q["topic"] = f"{subject}/{q['question_id']}"
            else:
                q["topic"] = self.config.grade_band + "/" + q["topic"]
            q.setdefault("hint", "先写出已知条件，回忆相关概念，再判断各个选项。")
        custom = dict(id="curriculum-" + subject, title=subject + "小练习", category="课内练习",
                      topic=subject, prediction="先说说你对这一科最有把握或想弄清的一个点。",
                      activity="准备纸笔或课堂笔记。接下来只有两道检验题，可以先自己尝试，再看提示订正。",
                      reflection="写下准备使用的方法或概念。做完后也可在发现栏补充。",
                      example="先把题目中的已知条件和问题分开；计算时写一步检查一步，不必急着选答案。",
                      creative=False, checks=checks, minutes="约10分钟")
        self._start(custom)

    def _start(self, task, include_reviews=True):
        self._save_duration()
        candidates = list(REVIEW_QUESTIONS)
        for attempt in self.records.exploration_attempts:
            candidates.extend(attempt.get("task", {}).get("checks", []))
        candidates.extend(task["checks"])
        reviews = self.records.due_exploration_questions(candidates, limit=1) if include_reviews else []
        # 不在同一任务内重复一道题；复习计入总共2—3题。
        ids = {q["question_id"] for q in task["checks"]}
        reviews = [q for q in reviews if q["question_id"] not in ids]
        self.session = self.records.start_exploration(task, reviews)
        self.session = self.records.update_exploration(self.session["id"], task=deepcopy(task))
        self._last_time = time.monotonic()
        self._render()

    def _resume(self, session_id):
        self.session = self.records.exploration_attempt(session_id)
        self._last_time = time.monotonic()
        self._render()

    def _save(self, **values):
        self.session = self.records.update_exploration(self.session["id"], **values)

    def _save_duration(self):
        if self.session and self.session["status"] == "active":
            elapsed = max(0, int(time.monotonic() - self._last_time))
            self._save(duration_seconds=self.session["duration_seconds"] + elapsed)
        self._last_time = time.monotonic()

    def pause_session(self):
        self._save_duration()
        self.session = None

    def _questions(self):
        task = self.session["task"]
        return self.session["review_questions"] + task["checks"]

    def _render(self):
        self._clear()
        task = self.session["task"]
        self._label(task["title"], True)
        step = self.session["step"]
        labels = ["1 / 4  先猜一下", "2 / 4  操作或阅读", "3 / 4  说说发现", "4 / 4  小检验"]
        self._label(labels[min(step, 3)])
        self._button("保存进度，回到选择页", self.reset)
        if step == 0:
            self._label(task["prediction"])
            self.editor = QTextEdit()
            self.editor.setPlaceholderText("可以写猜测，也可以写“暂时不知道，想试试……”")
            self.editor.setPlainText(self.session["prediction"])
            self.editor.setMinimumHeight(120)
            self.layout.addWidget(self.editor)
            button = self._button("记下猜测，去试试", lambda: self._next_step(1))
            button.setEnabled(bool(self.editor.toPlainText().strip()))
            self.editor.textChanged.connect(lambda: self._edit("prediction", button))
        elif step == 1:
            self._label(task["activity"])
            if self.records.needs_support(task["topic"]):
                self._label("上次这里需要帮助，这次先看一个小例子：\n" + task["example"])
                self._save(scaffold=True)
            self._button("看看一个例子", self._show_example)
            self.done = QCheckBox("我已操作、阅读，或写下可行的实验方案")
            self.layout.addWidget(self.done)
            button = self._button("说说我的发现", lambda: self._next_step(2))
            button.setEnabled(False)
            self.done.toggled.connect(button.setEnabled)
        elif step == 2:
            self._label(task["reflection"])
            self.editor = QTextEdit()
            self.editor.setPlaceholderText("写下观察、两种结局或作品说明。真实记录与预测不同的结果也很好。")
            self.editor.setPlainText(self.session["reflection"])
            self.editor.setMinimumHeight(150)
            self.layout.addWidget(self.editor)
            button = self._button("保存发现，做小检验", lambda: self._next_step(3))
            button.setEnabled(bool(self.editor.toPlainText().strip()))
            self.editor.textChanged.connect(lambda: self._edit("reflection", button))
        else:
            self._render_check()
        self.layout.addStretch()

    def _edit(self, field, button):
        value = self.editor.toPlainText()[:4000]
        self._save(**{field: value})
        button.setEnabled(bool(value.strip()))

    def _next_step(self, step):
        self._save_duration()
        self._save(step=step)
        self._render()

    def _show_example(self):
        self._save(scaffold=True)
        self._label(self.session["task"]["example"])

    def _render_check(self):
        questions = self._questions()
        index = len(self.session["answers"])
        if index >= len(questions):
            self._render_finish()
            return
        self.question = questions[index]
        is_review = index < len(self.session["review_questions"])
        self._label(f"第 {index + 1} / {len(questions)} 题" + (" · 隔几天再试的新题" if is_review else ""))
        self._label(self.question["question"])
        self.group = QButtonGroup(self)
        ready = self.session.get("answer_ready", False)
        for i, choice in enumerate(self.question["choices"]):
            radio = QRadioButton(choice)
            self.group.addButton(radio, i)
            radio.setEnabled(not ready)
            self.layout.addWidget(radio)
        self.feedback = self._label(self.session.get("feedback", ""))
        self.hint_button = self._button("给我一点提示", self._hint)
        self.hint_button.setEnabled(not ready and not bool(self.session["first_selected"]))
        self.submit = self._button("提交订正" if self.session["first_selected"] else "提交答案", self._submit_answer)
        self.submit.setEnabled(not ready)
        self.next_button = self._button("我已查看解释，继续", self._accept_check)
        self.next_button.setEnabled(ready)

    def _hint(self):
        self._save(hint_used=True, feedback=self.question.get("hint", "先想一想已知条件。"))
        self.feedback.setText(self.session["feedback"])

    def _submit_answer(self):
        index = self.group.checkedId()
        if index < 0:
            self.feedback.setText("先选一个答案。不确定时可以看提示。")
            return
        selected = "ABCD"[index]
        if not self.session["first_selected"]:
            independent_support = self.session["hint_used"] or self.session["scaffold"]
            self._save(first_selected=selected, hint_used=independent_support)
            if selected == self.question["answer"]:
                self._save(answer_ready=True, feedback="这次答对了。\n" + self.question["explanation"])
            else:
                previous = self.session["answers"][-1:] or []
                two_wrong = previous and previous[0]["first_selected"] != previous[0]["answer"]
                text = "先不用重做整套。提示：" + self.question.get("hint", "逐项检查条件。")
                if two_wrong:
                    text += "\n连续两题卡住了，先看小例子：\n" + self.session["task"]["example"]
                    self._save(scaffold=True)
                self._save(hint_used=True, feedback=text + "\n还有一次订正机会。")
        else:
            self._save(correction_selected=selected, answer_ready=True,
                feedback=("订正成功。" if selected == self.question["answer"] else "这次先跟着解释理解，不用再刷一遍。") +
                f"\n正确答案：{self.question['answer']}\n" + self.question["explanation"])
        self._render()

    def _accept_check(self):
        if not self.session.get("answer_ready"):
            return
        self.session = self.records.record_exploration_check(self.session["id"], self.question,
            self.session["first_selected"], self.session["correction_selected"], self.session["hint_used"], reviewed=True)
        self._save(first_selected="", correction_selected="", hint_used=False, answer_ready=False, feedback="")
        self._render()

    def _render_finish(self):
        self._label("小检验完成。可以补充你的发现，再给这个任务一个评价。")
        self.editor = QTextEdit()
        self.editor.setPlainText(self.session["reflection"])
        self.layout.addWidget(self.editor)
        self.rating = QComboBox()
        self.rating.addItems(["有意思", "一般", "不想再做"])
        self.rating.setCurrentText(self.session.get("rating", "一般"))
        self.layout.addWidget(self.rating)
        self._button("保存这个任务", self._finish)

    def _finish(self):
        reflection = self.editor.toPlainText().strip()
        if not reflection:
            self._label("请保留一句发现或作品说明。")
            return
        self._save_duration()
        self._save(reflection=reflection[:4000], rating=self.rating.currentText())
        self.session = self.records.finish_exploration(self.session["id"], len(self._questions()))
        actual = self.records.award_exploration(
            self.session["id"], self.config.exploration_base_minutes(),
            self.config.exploration_reward_minutes,
            allow_increase=self.config.family_schedule_enabled)
        self.records_changed.emit()
        self._clear()
        self._label("这次探索已保存", True)
        independent = sum(a["independent"] for a in self.session["answers"])
        self._label(f"独立答对 {independent} 题；提示和订正已另外记录。完成任务和掌握知识分开看。")
        if self.session["status"] == "pending_parent":
            self._label("这是一份创作。请家长从“兴趣与进步”报告看作品、确认完成；不按作品好坏打分。当天确认才可领取当天奖励。")
        else:
            self._label(f"本次增加 {actual} 分钟。每天最多一次，重复完成不会增加额度。")
        self._button("回到选择页", self.reset)
        self.layout.addStretch()
