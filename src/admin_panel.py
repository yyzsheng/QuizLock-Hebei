"""家长密码与中文设置、学习报告界面。"""
from __future__ import annotations

import html
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
    QScrollArea,
)

from config import Config, DEFAULT_ADMIN_PASSWORD
from records import LearningRecords


def prompt_admin_password(config: Config, parent: Optional[QWidget] = None) -> bool:
    password, ok = QInputDialog.getText(
        parent,
        "家长验证",
        "请输入家长密码：",
        QLineEdit.EchoMode.Password,
    )
    if not ok:
        return False
    if config.verify_password(password):
        return True
    QMessageBox.warning(parent, "密码错误", "家长密码不正确。")
    return False


class StudyReportDialog(QDialog):
    def __init__(self, records: LearningRecords, parent: Optional[QWidget] = None, config=None) -> None:
        super().__init__(parent)
        self._records = records
        self._config = config
        self.setWindowTitle("家长学习后台 — 试卷记录与错题本")
        self.resize(980, 700)
        root = QVBoxLayout(self)
        self._summary = QLabel()
        self._summary.setWordWrap(True)
        self._summary.setStyleSheet(
            "background:#EFF6FF; border:1px solid #BFDBFE; border-radius:8px; "
            "padding:12px; font-size:14px;"
        )
        root.addWidget(self._summary)

        self._tabs = QTabWidget()
        root.addWidget(self._tabs, 1)
        from exploration_report import ExplorationReport
        self._exploration_report = ExplorationReport(config, records)
        self._tabs.addTab(self._exploration_report, "兴趣与进步")
        gate_report = QTextBrowser()
        gate_report.setPlainText(records.study_gate.report())
        self._tabs.addTab(gate_report, "每日必做练习")

        paper_page = QWidget()
        paper_layout = QHBoxLayout(paper_page)
        self._paper_list = QListWidget()
        self._paper_list.setMinimumWidth(245)
        self._paper_list.currentRowChanged.connect(self._show_paper_attempt)
        paper_layout.addWidget(self._paper_list)
        self._paper_viewer = QTextBrowser()
        paper_layout.addWidget(self._paper_viewer, 1)
        self._tabs.addTab(paper_page, "试卷记录")

        mistake_page = QWidget()
        mistake_layout = QVBoxLayout(mistake_page)
        self._mistake_viewer = QTextBrowser()
        mistake_layout.addWidget(self._mistake_viewer)
        self._tabs.addTab(mistake_page, "错题本")

        row = QHBoxLayout()
        clear_button = QPushButton("清空错题本")
        clear_button.clicked.connect(self._clear_mistakes)
        close_button = QPushButton("关闭")
        close_button.clicked.connect(self.accept)
        row.addWidget(clear_button)
        row.addStretch()
        row.addWidget(close_button)
        root.addLayout(row)
        self._refresh()

    @staticmethod
    def _choice_text(item: dict, letter: str) -> str:
        for choice in item.get("choices", []):
            if str(choice).startswith(letter + "."):
                return str(choice)
        return letter or "未记录"

    def _refresh(self) -> None:
        summary = self._records.summary()
        used_minutes = int(summary["used_seconds"]) // 60
        earned_minutes = int(summary["earned_seconds"]) // 60
        day = self._records.study_gate.data["days"].get(summary["date"], {})
        slots = day.get("slots", [])
        events = day.get("events", [])
        self._summary.setText(
            f"今日必做：提交 {sum(s['submitted'] for s in slots)}/16 题，独立答对 {sum(s['scored'] for s in slots)} 题，"
            f"提示 {sum(bool(e.get('hint_used')) for e in events)} 次，补题 {max(0, len(events)-16)} 次\n"
            f"旧版试卷今日答题：{summary['answers']}题　答对：{summary['correct']}题　"
            f"正确率：{summary['accuracy']}%\n"
            f"试卷达标：{summary['challenges_passed']}份　未达标：{summary['challenges_failed']}份　"
            f"获得时间：{earned_minutes}分钟　已使用：{used_minutes}分钟\n"
            f"已保存试卷：{summary['paper_count']}份（最多100份）　"
            f"错题本：{summary['mistake_count']}条（最多300条）\n"
            f"旧题掌握标记：{summary['mastered_count']}题（到期仍会复习）　"
            f"有学习记录：{summary['progress_count']}题　"
            f"入学测试：{'已完成' if summary['placement_completed'] else '未完成'}"
        )
        self._paper_list.clear()
        attempts = self._records.paper_attempts
        for attempt in attempts:
            status = "达标" if attempt.get("passed") else "未达标"
            self._paper_list.addItem(
                f"{attempt.get('time', '')[:16]}　{attempt.get('correct', 0)}/"
                f"{attempt.get('total', 0)}　{status}"
            )
        if attempts:
            self._paper_list.setCurrentRow(0)
        else:
            self._paper_viewer.setHtml("<h3>还没有完整试卷记录</h3><p>孩子交卷后会自动保存在这里。</p>")

        mistakes = self._records.mistakes
        if not mistakes:
            self._mistake_viewer.setHtml("<h3>暂时没有错题</h3><p>继续保持！</p>")
            return
        parts = ["<h2>最近错题</h2>"]
        for index, item in enumerate(mistakes[:100], 1):
            selected = self._choice_text(item, str(item.get("selected", "")))
            correct = self._choice_text(item, str(item.get("answer", "")))
            parts.append(
                f"<hr><p><b>{index}. [{html.escape(str(item.get('subject', '')))}] "
                f"{html.escape(str(item.get('question', '')))}</b></p>"
                f"<p>孩子选择：<span style='color:#B91C1C'>{html.escape(selected)}</span><br>"
                f"正确答案：<span style='color:#047857'>{html.escape(correct)}</span><br>"
                f"解析：{html.escape(str(item.get('explanation', '')))}<br>"
                f"时间：{html.escape(str(item.get('time', '')))}</p>"
            )
        self._mistake_viewer.setHtml("".join(parts))

    def _show_paper_attempt(self, index: int) -> None:
        attempts = self._records.paper_attempts
        if index < 0 or index >= len(attempts):
            return
        attempt = attempts[index]
        duration = int(attempt.get("duration_seconds", 0))
        minutes, seconds = divmod(duration, 60)
        status = "达标" if attempt.get("passed") else "未达标"
        status_color = "#047857" if attempt.get("passed") else "#B91C1C"
        parts = [
            f"<h2>{html.escape(str(attempt.get('time', '')))} 综合测试卷</h2>",
            f"<p><b>成绩：</b>{attempt.get('correct', 0)}/{attempt.get('total', 0)}　"
            f"正确率 {attempt.get('accuracy', 0)}%　"
            f"<span style='color:{status_color}'><b>{status}</b></span>　"
            f"用时 {minutes}分{seconds:02d}秒</p>",
        ]
        subject_parts = []
        for subject in ("数学", "英语", "四大名著"):
            stats = attempt.get("subject_stats", {}).get(subject)
            if stats:
                subject_parts.append(
                    f"{subject}：{stats.get('correct', 0)}/{stats.get('total', 0)}"
                )
        if subject_parts:
            parts.append(f"<p><b>分科：</b>{'　'.join(subject_parts)}</p>")

        parts.append("<h3>每题作答明细</h3>")
        for number, item in enumerate(attempt.get("answers", []), 1):
            selected = self._choice_text(item, str(item.get("selected", "")))
            correct = self._choice_text(item, str(item.get("answer", "")))
            is_correct = bool(item.get("is_correct"))
            result = "正确" if is_correct else "错误"
            color = "#047857" if is_correct else "#B91C1C"
            parts.append(
                f"<hr><p><b>{number}. [{html.escape(str(item.get('subject', '')))}] "
                f"{html.escape(str(item.get('question', '')))}</b></p>"
                f"<p><span style='color:{color}'><b>{result}</b></span><br>"
                f"孩子选择：{html.escape(selected)}<br>"
                f"正确答案：{html.escape(correct)}<br>"
                f"解析：{html.escape(str(item.get('explanation', '')))}</p>"
            )
        self._paper_viewer.setHtml("".join(parts))

    def _clear_mistakes(self) -> None:
        reply = QMessageBox.question(
            self,
            "确认清空",
            "确定要清空全部错题记录吗？此操作不能撤销。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._records.clear_mistakes()
            self._refresh()


class AdminPanel(QDialog):
    def __init__(
        self,
        config: Config,
        records: LearningRecords,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._records = records
        self._lock_now_requested = False
        self.setWindowTitle("QuizLock 学习闯关版 — 家长设置")
        self.setMinimumWidth(540)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self._build_ui()
        self._load_values()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        root = QVBoxLayout(body)
        self.resize(630, 780)
        root.setSpacing(12)

        intro = QLabel(
            "探索模式：每天一个10—15分钟小任务，先尝试、再表达、可订正。旧版综合试卷仍可切换使用。"
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("color:#334155; padding:4px;")
        root.addWidget(intro)
        exploration_group = QGroupBox("学习方式与两周试行")
        form = QFormLayout(exploration_group)
        self._mode_combo = QComboBox()
        self._mode_combo.addItem("探索模式（基础娱乐＋短任务）", "exploration")
        self._mode_combo.addItem("旧版综合试卷", "legacy")
        form.addRow("学习模式：", self._mode_combo)
        self._study_gate_cb = QCheckBox("启用每日必做练习：通过后才能使用电脑（探索模式）")
        form.addRow(self._study_gate_cb)
        gate_note = QLabel("英语8题＋数学8题，全部提交后独立答对至少8题即通过；不足8题可补做同类新题。学习用时只记录，不设最低时长。每天一次，重启不清零，不增加电脑时间。内容是初二基础巩固，尚未与当前课本章节同步。")
        gate_note.setWordWrap(True)
        form.addRow(gate_note)
        grant_button = QPushButton("批准今日使用（不增加额度）")
        grant_button.clicked.connect(self._approve_study_gate)
        form.addRow(grant_button)
        self._base_spin = QSpinBox()
        self._base_spin.setRange(0, 240)
        self._base_spin.setSuffix(" 分钟 / 天")
        form.addRow("探索基础娱乐：", self._base_spin)
        self._family_schedule_cb = QCheckBox("按微软家庭的工作日／周末额度设置 QuizLock")
        form.addRow(self._family_schedule_cb)
        self._family_weekday_spin = QSpinBox()
        self._family_weekday_spin.setRange(0, 480)
        self._family_weekday_spin.setSuffix(" 分钟")
        form.addRow("微软家庭工作日额度：", self._family_weekday_spin)
        self._family_weekend_spin = QSpinBox()
        self._family_weekend_spin.setRange(0, 480)
        self._family_weekend_spin.setSuffix(" 分钟")
        form.addRow("微软家庭周六日额度：", self._family_weekend_spin)
        self._family_extra_spin = QSpinBox()
        self._family_extra_spin.setRange(0, 240)
        self._family_extra_spin.setSuffix(" 分钟")
        form.addRow("QuizLock 多出的时间：", self._family_extra_spin)
        self._family_schedule_cb.toggled.connect(self._base_spin.setDisabled)
        self._family_schedule_cb.toggled.connect(self._family_weekday_spin.setEnabled)
        self._family_schedule_cb.toggled.connect(self._family_weekend_spin.setEnabled)
        self._family_schedule_cb.toggled.connect(self._family_extra_spin.setEnabled)
        self._explore_reward_spin = QSpinBox()
        self._explore_reward_spin.setRange(0, 10)
        self._explore_reward_spin.setSuffix(" 分钟 / 天（最多一次）")
        form.addRow("探索学习奖励：", self._explore_reward_spin)
        info = QLabel("家庭额度需手工填写，程序无法读取微软家庭网站的实时设置；如网站改动，请在这里同步修改。工作日为周一至周五。启用时间表后，当天只补发增加的额度，不追回已用时间。最终上限还会加上学习奖励；若要恰好多40分钟，请把奖励设为0。")
        info.setWordWrap(True)
        form.addRow(info)
        root.addWidget(exploration_group)

        quiz_group = QGroupBox("题库与旧版试卷规则")
        quiz_form = QFormLayout(quiz_group)
        self._grade_combo = QComboBox()
        self._grade_combo.addItem("初一题库", "grade_7_hebei")
        self._grade_combo.addItem("初二题库（非特定教材完整同步）", "grade_8_hebei")
        quiz_form.addRow("使用题库：", self._grade_combo)
        self._questions_spin = QSpinBox()
        self._questions_spin.setRange(5, 50)
        self._questions_spin.setSuffix(" 题 / 张")
        quiz_form.addRow("每张试卷题数：", self._questions_spin)

        self._accuracy_spin = QSpinBox()
        self._accuracy_spin.setRange(50, 100)
        self._accuracy_spin.setSuffix(" %")
        quiz_form.addRow("达标正确率：", self._accuracy_spin)

        self._reward_spin = QSpinBox()
        self._reward_spin.setRange(1, 120)
        self._reward_spin.setSuffix(" 分钟")
        quiz_form.addRow("每张达标奖励：", self._reward_spin)
        root.addWidget(quiz_group)

        time_group = QGroupBox("每日时间")
        time_form = QFormLayout(time_group)
        self._daily_spin = QSpinBox()
        self._daily_spin.setRange(15, 480)
        self._daily_spin.setSuffix(" 分钟 / 天")
        time_form.addRow("孩子每日累计上限：", self._daily_spin)
        note = QLabel("此处上限仅用于旧版试卷。探索模式的上限是基础额度＋当日学习奖励；家长临时放行单独记录。")
        note.setWordWrap(True)
        note.setStyleSheet("color:#64748B;")
        time_form.addRow(note)
        root.addWidget(time_group)

        behavior_group = QGroupBox("启动与行为")
        behavior_form = QFormLayout(behavior_group)
        self._lock_startup_cb = QCheckBox("程序启动时打开学习页面")
        behavior_form.addRow(self._lock_startup_cb)
        self._start_windows_cb = QCheckBox("登录Windows后自动启动")
        behavior_form.addRow(self._start_windows_cb)
        self._audio_guard_cb = QCheckBox("微软家庭限时或 Windows 锁屏时静音并尝试暂停播放")
        behavior_form.addRow(self._audio_guard_cb)
        self._lock_now_button = QPushButton("保存并立即锁屏")
        self._lock_now_button.clicked.connect(self._request_lock_now)
        behavior_form.addRow(self._lock_now_button)
        root.addWidget(behavior_group)

        security_group = QGroupBox("家长与学习记录")
        security_form = QFormLayout(security_group)
        report_button = QPushButton("查看兴趣与进步、确认作品、两周观察及旧试卷")
        report_button.clicked.connect(self._show_report)
        security_form.addRow(report_button)
        password_button = QPushButton("更改家长密码")
        password_button.clicked.connect(self._change_password)
        security_form.addRow(password_button)
        if self._config.uses_default_password:
            warning = QLabel(f"当前仍是初始密码 {DEFAULT_ADMIN_PASSWORD}，请马上更改。")
            warning.setStyleSheet("color:#B91C1C; font-weight:bold;")
            security_form.addRow(warning)
        root.addWidget(security_group)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("保存")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self._save_and_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _load_values(self) -> None:
        self._study_gate_cb.setChecked(self._config.study_gate_preference)
        self._mode_combo.currentIndexChanged.connect(
            lambda: self._study_gate_cb.setEnabled(self._mode_combo.currentData() == "exploration"))
        self._mode_combo.setCurrentIndex(max(0, self._mode_combo.findData(self._config.learning_mode)))
        self._base_spin.setValue(self._config.base_minutes)
        self._family_weekday_spin.setValue(self._config.family_weekday_minutes)
        self._family_weekend_spin.setValue(self._config.family_weekend_minutes)
        self._family_extra_spin.setValue(self._config.family_extra_minutes)
        self._family_schedule_cb.setChecked(self._config.family_schedule_enabled)
        self._base_spin.setDisabled(self._config.family_schedule_enabled)
        for spin in (self._family_weekday_spin, self._family_weekend_spin, self._family_extra_spin):
            spin.setEnabled(self._config.family_schedule_enabled)
        self._explore_reward_spin.setValue(self._config.exploration_reward_minutes)
        grade_index = self._grade_combo.findData(self._config.grade_band)
        self._grade_combo.setCurrentIndex(max(0, grade_index))
        self._questions_spin.setValue(self._config.challenge_questions)
        self._accuracy_spin.setValue(self._config.minimum_accuracy)
        self._reward_spin.setValue(self._config.reward_minutes)
        self._daily_spin.setValue(self._config.daily_screen_minutes)
        self._lock_startup_cb.setChecked(self._config.lock_on_startup)
        self._start_windows_cb.setChecked(self._config.start_with_windows)
        self._audio_guard_cb.setChecked(self._config.family_audio_guard)

    def _save(self) -> None:
        self._config.study_gate_enabled = self._study_gate_cb.isChecked()
        self._config.learning_mode = self._mode_combo.currentData()
        self._config.base_minutes = self._base_spin.value()
        self._config.family_schedule_enabled = self._family_schedule_cb.isChecked()
        self._config.family_weekday_minutes = self._family_weekday_spin.value()
        self._config.family_weekend_minutes = self._family_weekend_spin.value()
        self._config.family_extra_minutes = self._family_extra_spin.value()
        self._config.exploration_reward_minutes = self._explore_reward_spin.value()
        self._config.grade_band = str(self._grade_combo.currentData())
        self._config.challenge_questions = self._questions_spin.value()
        self._config.minimum_accuracy = self._accuracy_spin.value()
        self._config.reward_minutes = self._reward_spin.value()
        self._config.daily_screen_minutes = self._daily_spin.value()
        self._config.lock_on_startup = self._lock_startup_cb.isChecked()
        self._config.start_with_windows = self._start_windows_cb.isChecked()
        self._config.family_audio_guard = self._audio_guard_cb.isChecked()
        self._config.save()

    def _save_and_accept(self) -> None:
        self._save()
        self.accept()

    def _approve_study_gate(self) -> None:
        reply = QMessageBox.question(self, "批准今日使用", "批准今天跳过尚未通过的练习？\n会记录为家长放行，不标记为已经掌握，也不会增加电脑时间。", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self._records.study_gate.approve_parent()
            QMessageBox.information(self, "已批准", "今天可以使用剩余额度。返回学习页后点击进入电脑即可。")

    @property
    def lock_now_requested(self) -> bool:
        return self._lock_now_requested

    def _request_lock_now(self) -> None:
        self._save()
        self._lock_now_requested = True
        self.accept()

    def _show_report(self) -> None:
        StudyReportDialog(self._records, self, config=self._config).exec()

    def _change_password(self) -> None:
        old_password, ok = QInputDialog.getText(
            self, "更改密码", "请输入当前家长密码：", QLineEdit.EchoMode.Password
        )
        if not ok:
            return
        if not self._config.verify_password(old_password):
            QMessageBox.warning(self, "密码错误", "当前密码不正确。")
            return
        new_password, ok = QInputDialog.getText(
            self, "更改密码", "请输入新密码（至少6位）：", QLineEdit.EchoMode.Password
        )
        if not ok:
            return
        if len(new_password) < 6 or new_password == DEFAULT_ADMIN_PASSWORD:
            QMessageBox.warning(self, "密码太短", "新密码至少需要6位，不能使用初始密码。")
            return
        confirm, ok = QInputDialog.getText(
            self, "更改密码", "请再次输入新密码：", QLineEdit.EchoMode.Password
        )
        if not ok:
            return
        if new_password != confirm:
            QMessageBox.warning(self, "两次不一致", "两次输入的新密码不一致。")
            return
        self._config.set_password(new_password)
        self._config.save()
        QMessageBox.information(self, "修改成功", "家长密码已经修改，请妥善保存。")
