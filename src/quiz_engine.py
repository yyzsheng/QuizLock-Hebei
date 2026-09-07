"""数学、英语、四大名著按固定比例组成的整张试卷组件。"""
from __future__ import annotations

import html
import math
import random
import time
from typing import Optional

from PyQt6.QtCore import QTimer, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config import Config
from questions import PLACEMENT_QUESTIONS, QUESTIONS
from records import LearningRecords


class QuizEngine(QWidget):
    quiz_passed = pyqtSignal(int)
    quiz_failed = pyqtSignal()
    question_reward_changed = pyqtSignal(int, str)
    SUBJECT_PATTERN = ("数学", "英语", "数学", "英语", "四大名著")
    CLASSICS_WORKS = ("《三国演义》", "《水浒传》", "《西游记》", "《红楼梦》")

    def __init__(
        self,
        config: Config,
        records: LearningRecords,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._records = records
        self._paper_questions: list[dict] = []
        self._answer_groups: list[QButtonGroup] = []
        self._question_cards: list[QGroupBox] = []
        self._feedback_labels: list[QLabel] = []
        self._started_at = time.monotonic()
        self._submitted = False
        self._passed = False
        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.timeout.connect(self._update_status)
        self._setup_ui()
        self.reset()

    def _setup_ui(self) -> None:
        self.setObjectName("QuizEngine")
        self.setStyleSheet("""
            QWidget#QuizEngine { background: transparent; }
            QLabel#paperTitle { color: white; font-size: 18px; font-weight: bold; }
            QLabel#paperInfo { color: #D7E4F5; font-size: 12px; }
            QLabel#paperStatus { color: #FFE7A0; font-size: 13px; font-weight: bold; }
            QScrollArea { border: 1px solid rgba(255,255,255,0.22); border-radius: 10px; }
            QWidget#paperBody { background: #F1F5F9; }
            QGroupBox[class="questionCard"] {
                background: white; color: #0F172A; border: 1px solid #CBD5E1;
                border-radius: 7px; margin-top: 8px; padding: 7px;
                font-size: 13px; font-weight: bold;
            }
            QGroupBox[class="questionCard"]::title {
                subcontrol-origin: margin; left: 12px; padding: 0 6px; color: #1D4ED8;
            }
            QGroupBox[class="questionCard"][missing="true"] { border: 2px solid #DC2626; }
            QGroupBox[class="questionCard"][result="correct"] { border: 2px solid #16A34A; }
            QGroupBox[class="questionCard"][result="wrong"] { border: 2px solid #DC2626; }
            QLabel[class="questionText"] { color: #0F172A; font-size: 14px; font-weight: bold; }
            QRadioButton { color: #1E293B; font-size: 13px; padding: 2px 5px; spacing: 6px; }
            QRadioButton:hover { background: #EFF6FF; border-radius: 5px; }
            QLabel[class="answerFeedback"] { color: #334155; font-size: 13px; padding: 8px; }
            QPushButton#paperAction {
                background:#2563EB; color:white; border:none; border-radius:9px;
                padding:8px 24px; font-size:14px; font-weight:bold;
            }
            QPushButton#paperAction:hover { background:#3B82F6; }
            QPushButton#paperAction:disabled { background:#64748B; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 2, 6, 4)
        root.setSpacing(3)

        self._title_label = QLabel()
        self._title_label.setObjectName("paperTitle")
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self._title_label)

        self._info_label = QLabel()
        self._info_label.setObjectName("paperInfo")
        self._info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._info_label.setWordWrap(True)
        root.addWidget(self._info_label)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._paper_body = QWidget()
        self._paper_body.setObjectName("paperBody")
        self._paper_layout = QVBoxLayout(self._paper_body)
        self._paper_layout.setContentsMargins(10, 6, 10, 10)
        self._paper_layout.setSpacing(4)
        self._scroll.setWidget(self._paper_body)
        root.addWidget(self._scroll, 1)

        footer = QHBoxLayout()
        self._status_label = QLabel()
        self._status_label.setObjectName("paperStatus")
        footer.addWidget(self._status_label, 1)
        self._action_button = QPushButton("交卷并查看成绩")
        self._action_button.setObjectName("paperAction")
        self._action_button.clicked.connect(self._handle_action)
        footer.addWidget(self._action_button)
        root.addLayout(footer)

    @staticmethod
    def _difficulty_name(value: str) -> str:
        return {"easy": "基础", "moderate": "提高", "difficult": "挑战"}.get(value, "提高")

    @staticmethod
    def _desired_difficulty(index: int, total: int) -> str:
        ratio = index / max(1, total)
        if ratio < 0.30:
            return "easy"
        if ratio < 0.80:
            return "moderate"
        return "difficult"

    def _select_paper_questions(self) -> list[dict]:
        if self._config.grade_band == "grade_7_hebei" and not self._records.placement_completed:
            return self._records.eligible_questions(PLACEMENT_QUESTIONS)

        pool = self._records.eligible_questions(
            [
                item
                for item in QUESTIONS[self._config.grade_band]
                if item.get("kind", "practice") == "practice"
            ]
        )
        total = self._config.challenge_questions
        used: set[str] = set()
        work_cycle = list(self.CLASSICS_WORKS)
        random.shuffle(work_cycle)
        selected: list[dict] = []

        for index in range(total):
            subject = self.SUBJECT_PATTERN[index % len(self.SUBJECT_PATTERN)]
            difficulty = self._desired_difficulty(index, total)
            work = None
            if subject == "四大名著":
                classic_index = index // len(self.SUBJECT_PATTERN)
                work = work_cycle[classic_index % len(work_cycle)]

            def candidates(
                match_subject: bool,
                match_difficulty: bool,
                match_work: bool,
            ) -> list[dict]:
                return [
                    item for item in pool
                    if item["question"] not in used
                    and (not match_subject or item["subject"] == subject)
                    and (not match_difficulty or item["difficulty"] == difficulty)
                    and (not match_work or item.get("work") == work)
                ]

            choices = (
                candidates(True, True, bool(work))
                or candidates(True, False, bool(work))
                or candidates(True, True, False)
                or candidates(True, False, False)
                or candidates(False, True, False)
            )
            if not choices:
                choices = [item for item in pool if item["question"] not in used]
            if not choices:
                break
            question = random.choice(choices)
            selected.append(question)
            used.add(question["question"])
        return selected

    @staticmethod
    def _refresh_style(widget: QWidget) -> None:
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()

    @staticmethod
    def _choice_text(question: dict, letter: str) -> str:
        for choice in question.get("choices", []):
            if str(choice).startswith(letter + "."):
                return str(choice)
        return letter or "未作答"

    def _clear_paper(self) -> None:
        while self._paper_layout.count():
            item = self._paper_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._answer_groups.clear()
        self._question_cards.clear()
        self._feedback_labels.clear()

    def _build_question_card(self, index: int, question: dict) -> None:
        subject = str(question.get("subject", ""))
        work = str(question.get("work", ""))
        difficulty = self._difficulty_name(str(question.get("difficulty", "")))
        heading = f"第 {index + 1} 题　{subject}"
        if work:
            heading += f" · {work}"
        heading += f"　[{difficulty}]"

        card = QGroupBox(heading)
        card.setProperty("class", "questionCard")
        card.setProperty("missing", False)
        card.setProperty("result", "")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(3)

        question_label = QLabel(str(question.get("question", "")))
        question_label.setProperty("class", "questionText")
        question_label.setWordWrap(True)
        layout.addWidget(question_label)

        group = QButtonGroup(card)
        raw_choices = list(question.get("choices", []))
        # 短选项使用两列，长句保持单列，避免英语阅读选项被截断。
        use_two_columns = max((len(str(choice)) for choice in raw_choices), default=0) <= 34
        option_grid = QGridLayout()
        option_grid.setContentsMargins(0, 0, 0, 0)
        option_grid.setHorizontalSpacing(18)
        option_grid.setVerticalSpacing(1)
        option_grid.setColumnStretch(0, 1)
        option_grid.setColumnStretch(1, 1)
        for option_index, (letter, choice) in enumerate(zip("ABCD", raw_choices)):
            button = QRadioButton(str(choice))
            group.addButton(button, ord(letter))
            button.toggled.connect(self._update_status)
            row = option_index // 2 if use_two_columns else option_index
            column = option_index % 2 if use_two_columns else 0
            option_grid.addWidget(button, row, column)
        layout.addLayout(option_grid)

        feedback = QLabel()
        feedback.setProperty("class", "answerFeedback")
        feedback.setWordWrap(True)
        feedback.hide()
        layout.addWidget(feedback)

        self._paper_layout.addWidget(card)
        self._answer_groups.append(group)
        self._question_cards.append(card)
        self._feedback_labels.append(feedback)

    def _selected_answers(self) -> list[str]:
        answers: list[str] = []
        for group in self._answer_groups:
            checked_id = group.checkedId()
            answers.append(chr(checked_id) if checked_id in map(ord, "ABCD") else "")
        return answers

    def _elapsed_seconds(self) -> int:
        return max(0, int(time.monotonic() - self._started_at))

    @staticmethod
    def _format_duration(seconds: int) -> str:
        minutes, remaining = divmod(max(0, int(seconds)), 60)
        return f"{minutes:02d}:{remaining:02d}"

    def _update_status(self) -> None:
        if self._submitted:
            return
        answered = sum(bool(answer) for answer in self._selected_answers())
        total = len(self._paper_questions)
        self._status_label.setText(
            f"已答 {answered}/{total} 题　用时 {self._format_duration(self._elapsed_seconds())}"
        )

    def _handle_action(self) -> None:
        if not self._submitted:
            self._submit_paper()
        elif self._passed:
            self._action_button.setEnabled(False)
            self.quiz_passed.emit(self._config.reward_minutes)
        else:
            self.reset()

    def _submit_paper(self) -> None:
        selections = self._selected_answers()
        missing = [index for index, answer in enumerate(selections) if not answer]
        for index, card in enumerate(self._question_cards):
            card.setProperty("missing", index in missing)
            self._refresh_style(card)
        if missing:
            self._status_label.setText(
                f"还有 {len(missing)} 题未完成，请答完后再交卷（第一道未答是第 {missing[0] + 1} 题）。"
            )
            self._scroll.ensureWidgetVisible(self._question_cards[missing[0]])
            return

        duration = self._elapsed_seconds()
        attempt = self._records.record_paper(
            self._paper_questions,
            selections,
            duration,
            self._config.minimum_accuracy,
        )
        self._elapsed_timer.stop()
        self._submitted = True
        self._passed = bool(attempt["passed"])

        for question, selected, group, card, feedback in zip(
            self._paper_questions,
            selections,
            self._answer_groups,
            self._question_cards,
            self._feedback_labels,
        ):
            correct = str(question.get("answer", ""))
            is_correct = selected == correct
            for button in group.buttons():
                button.setEnabled(False)
            card.setProperty("missing", False)
            card.setProperty("result", "correct" if is_correct else "wrong")
            self._refresh_style(card)
            if is_correct:
                result_text = (
                    "✓ 回答正确："
                    + html.escape(self._choice_text(question, correct))
                )
            else:
                result_text = (
                    f"✗ 你的答案：{html.escape(self._choice_text(question, selected))}<br>"
                    f"正确答案：{html.escape(self._choice_text(question, correct))}"
                )
            explanation = html.escape(str(question.get("explanation", "")))
            progress = self._records.progress_for(question)
            streak = int(progress.get("correct_streak", 0))
            if progress.get("mastered"):
                mastery = f"<br><b>掌握状态：</b>已连续答对5次，下次复习 {progress.get('next_review', '待安排')}。"
            else:
                mastery = f"<br><b>掌握进度：</b>连续答对 {streak}/5 次。"
            feedback.setText(f"{result_text}<br><b>解析：</b>{explanation}{mastery}")
            feedback.show()

        subject_parts = []
        for subject in ("数学", "英语", "四大名著"):
            stats = attempt.get("subject_stats", {}).get(subject)
            if stats:
                subject_parts.append(f"{subject} {stats['correct']}/{stats['total']}")
        passed_text = "达标" if self._passed else "未达标"
        self._title_label.setText(
            f"交卷完成：{attempt['correct']}/{attempt['total']}，"
            f"正确率 {attempt['accuracy']}%（{passed_text}）"
        )
        self._info_label.setText(
            "　".join(subject_parts)
            + f"　用时 {self._format_duration(duration)}；请认真查看下面每题的答案和解析。"
        )
        self._status_label.setText(
            "成绩和每题答案已保存，家长可以在学习报告中查看。"
        )
        if self._passed:
            self._action_button.setText(
                f"我已查看解析，领取 {self._config.reward_minutes} 分钟"
            )
        else:
            self._action_button.setText("我已查看解析，重新生成试卷")
            self.quiz_failed.emit()
        self._scroll.verticalScrollBar().setValue(0)

    def reset(self) -> None:
        self._elapsed_timer.stop()
        self._clear_paper()
        self._paper_questions = self._select_paper_questions()
        self._submitted = False
        self._passed = False
        self._started_at = time.monotonic()
        required = math.ceil(
            len(self._paper_questions) * self._config.minimum_accuracy / 100
        )
        is_placement = bool(self._paper_questions) and all(
            item.get("kind") == "placement" for item in self._paper_questions
        )
        grade_name = "河北初一" if self._config.grade_band == "grade_7_hebei" else "河北初二"
        if is_placement:
            self._title_label.setText("河北初一入学水平测试 · 共 20 题")
            self._info_label.setText(
                f"数学10题、英语10题；至少答对 {required} 题（{self._config.minimum_accuracy}%）"
                f"可获得 {self._config.reward_minutes} 分钟。只在首次使用时进行。"
            )
        else:
            self._title_label.setText(
                f"{grade_name}综合测试卷 · 共 {len(self._paper_questions)} 题"
            )
            self._info_label.setText(
                f"数学、英语、四大名著按 2:2:1 出题；至少答对 {required} 题（"
                f"{self._config.minimum_accuracy}%）可获得 {self._config.reward_minutes} 分钟。"
                "答题期间不提示对错，交卷后统一判分。"
            )
        for index, question in enumerate(self._paper_questions):
            self._build_question_card(index, question)
        self._paper_layout.addStretch()
        if self._paper_questions:
            self._status_label.setText("已答 0 题，请完成整张试卷后交卷。")
        else:
            self._status_label.setText("当前题库的所有题目都已掌握，请联系家长添加新题。")
        self._action_button.setText("交卷并查看成绩")
        self._action_button.setEnabled(bool(self._paper_questions))
        self._scroll.verticalScrollBar().setValue(0)
        self._elapsed_timer.start(1000)
        self.question_reward_changed.emit(self._config.reward_minutes, "paper")
