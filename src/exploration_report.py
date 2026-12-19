"""家长的兴趣、作品、复习与两周观察报告。"""
from datetime import date, timedelta
import html
import json
from pathlib import Path

from PyQt6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox,
    QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QSpinBox,
    QTabWidget, QTextBrowser, QTextEdit, QVBoxLayout, QWidget)


class ExplorationReport(QWidget):
    def __init__(self, config, records, parent=None):
        super().__init__(parent)
        self.config, self.records = config, records
        root = QVBoxLayout(self)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        root.addWidget(self.summary)
        tabs = QTabWidget()
        root.addWidget(tabs, 1)
        page = QWidget()
        layout = QHBoxLayout(page)
        self.attempt_list = QListWidget()
        self.attempt_list.setMaximumWidth(260)
        self.attempt_list.currentRowChanged.connect(self._show_attempt)
        layout.addWidget(self.attempt_list)
        self.viewer = QTextBrowser()
        self.viewer.setOpenExternalLinks(False)
        layout.addWidget(self.viewer, 1)
        tabs.addTab(page, "主题与作品")
        self.reviews = QTextBrowser()
        tabs.addTab(self.reviews, "隔几天是否还会")
        observation_page = QWidget()
        ol = QVBoxLayout(observation_page)
        intro = QLabel("每天约10分钟：听一个发现、看一个作品、帮一个卡点。前3天先观察，第二周看变化。未知时保留空白，不猜测孩子的感受。")
        intro.setWordWrap(True)
        ol.addWidget(intro)
        form = QFormLayout()
        self.spontaneous = QCheckBox("今天至少一次不用催就开始或主动要求继续")
        self.tried = QCheckBox("愿意动手尝试")
        self.explained = QCheckBox("能解释实际学到的东西（请在下面记具体内容）")
        for control in (self.spontaneous, self.tried, self.explained):
            form.addRow(control)
        self.conflict = QComboBox()
        self.conflict.addItems(["未观察", "减少", "差不多", "增加"])
        form.addRow("亲子冲突：", self.conflict)
        self.minutes = QSpinBox()
        self.minutes.setRange(0, 240)
        self.minutes.setValue(10)
        form.addRow("今天陪伴分钟：", self.minutes)
        self.note = QTextEdit()
        self.note.setPlaceholderText("具体发现、卡点、作品位置；不需要每条娱乐视频都总结。")
        self.note.setMaximumHeight(100)
        form.addRow("观察笔记：", self.note)
        ol.addLayout(form)
        save = QPushButton("保存今天的观察（可更新）")
        save.clicked.connect(self._save_observation)
        ol.addWidget(save)
        self.observations = QTextBrowser()
        ol.addWidget(self.observations, 1)
        tabs.addTab(observation_page, "两周观察")
        row = QHBoxLayout()
        self.approve = QPushButton("我已看过这份作品，确认完成")
        self.approve.clicked.connect(self._approve)
        self.approve.setEnabled(False)
        row.addWidget(self.approve)
        export = QPushButton("导出探索记录 JSON")
        export.clicked.connect(self._export)
        row.addWidget(export)
        root.addLayout(row)
        saved = records.exploration_observations.get(date.today().isoformat(), {})
        for key in ("spontaneous", "tried", "explained"):
            getattr(self, key).setChecked(bool(saved.get(key)))
        self.conflict.setCurrentText(saved.get("conflict", "未观察"))
        self.minutes.setValue(saved.get("parent_minutes", 10))
        self.note.setPlainText(saved.get("note", ""))
        self.refresh()

    def refresh(self):
        ledger = self.records.summary()
        self.summary.setText(
            f"今日基础 {ledger['base_seconds'] // 60} 分钟 · 学习奖励 {ledger['learning_reward_seconds'] // 60} 分钟 · "
            f"家长放行 {ledger['parent_grant_seconds'] // 60} 分钟 · 旧版额度 {ledger['legacy_reward_seconds'] // 60} 分钟\n"
            f"今日已用 {ledger['used_seconds'] // 60} 分钟；作品是否完成与独立掌握分别记录。")
        self.attempts = self.records.exploration_attempts
        self.attempt_list.clear()
        for item in self.attempts:
            status = {"active": "可继续", "pending_parent": "待家长确认", "completed": "已完成"}[item["status"]]
            self.attempt_list.addItem(f"{item['date']} · {item['title']}\n{status} / {item.get('rating', '一般')}")
        if self.attempts:
            self.attempt_list.setCurrentRow(0)
        else:
            self.viewer.setPlainText("还没有探索记录。先让孩子选一个想试的任务。")
        parts = ["<h3>按知识点的复习记录</h3><p>间隔1、3、7、14天；当天重复答对不推进间隔。提示后答对与独立答对分开记录。</p>"]
        for topic, progress in self.records.topic_progress.items():
            parts.append(f"<p><b>{html.escape(topic)}</b><br>下次复习：{progress.get('next_review', '')}；"
                         f"独立成功：{progress.get('independent_successes', 0)}次；"
                         f"需帮助或未独立答对：{progress.get('supported_attempts', 0)}次；"
                         f"曾达到最长间隔阶段：{progress.get('highest_stage', 0) + 1}/4</p>")
        self.reviews.setHtml("".join(parts))
        observations = self.records.exploration_observations
        dates = [r["date"] for r in self.attempts] + list(observations)
        start = date.fromisoformat(min(dates)) if dates else date.today()
        baseline_end, week2, end = start + timedelta(days=2), start + timedelta(days=7), start + timedelta(days=13)
        rows = [v for k, v in observations.items() if week2.isoformat() <= k <= end.isoformat()]
        spontaneous = sum(r["spontaneous"] for r in rows)
        burden = round(sum(r["parent_minutes"] for r in rows) / len(rows), 1) if rows else None
        lines = [f"<h3>两周观察：{start} 至 {end}</h3>",
                 f"<p>基线：{start} 至 {baseline_end}。第二周主动开始或要求继续：{spontaneous}天；"
                 f"已记录日平均陪伴：{burden if burden is not None else '暂无记录'}分钟。</p>",
                 "<p>继续投入的参考：第二周至少两次主动参与、能讲出两个具体发现、陪伴约10分钟且冲突未增加。这里按天记录，是保守计数；请结合笔记判断，不自动给孩子贴标签。</p>"]
        for day, r in sorted(observations.items(), reverse=True):
            lines.append(f"<p><b>{day}</b> 主动：{'是' if r['spontaneous'] else '未记录到'}；"
                         f"尝试：{'是' if r['tried'] else '未记录到'}；能解释：{'是' if r['explained'] else '未记录到'}；"
                         f"冲突：{html.escape(r['conflict'])}；陪伴：{r['parent_minutes']}分<br>{html.escape(r['note'])}</p>")
        self.observations.setHtml("".join(lines))

    def _show_attempt(self, index):
        if not hasattr(self, "attempts") or not 0 <= index < len(self.attempts):
            self.approve.setEnabled(False)
            return
        item = self.attempts[index]
        self.approve.setEnabled(item["status"] == "pending_parent" and self.config is not None)
        esc = lambda value: html.escape(str(value)).replace("\n", "<br>")
        parts = [f"<h3>{esc(item['title'])}</h3><p>{esc(item['category'])} · {esc(item['rating'])}</p>",
                 f"<p><b>预测</b><br>{esc(item['prediction'])}</p>",
                 f"<p><b>发现 / 作品说明</b><br>{esc(item['reflection'])}</p>",
                 f"<p>已记录任务用时：{item['duration_seconds'] // 60}分钟；暂停和程序关闭时间不计入。</p>"]
        for answer in item["answers"]:
            parts.append(f"<hr><p><b>{esc(answer['question'])}</b><br>"
                         f"首次选择：{answer['first_selected']}；正确答案：{answer['answer']}；"
                         f"提示/例子：{'用过' if answer['hint_used'] else '未用'}；"
                         f"独立答对：{'是' if answer['independent'] else '否'}；"
                         f"订正选择：{answer['correction_selected'] or '无'}；"
                         f"订正成功：{'是' if answer['corrected'] else '否'}<br>{esc(answer['explanation'])}</p>")
        self.viewer.setHtml("".join(parts))

    def _approve(self):
        index = self.attempt_list.currentRow()
        if not self.config or not 0 <= index < len(self.attempts):
            return
        item = self.attempts[index]
        if self.records.approve_exploration(item["id"]):
            actual = self.records.award_exploration(
                item["id"], self.config.exploration_base_minutes(),
                self.config.exploration_reward_minutes,
                allow_increase=self.config.family_schedule_enabled) if self.config.learning_mode == "exploration" else 0
            self.refresh()
            QMessageBox.information(self, "已确认", f"作品已确认完成。本次增加 {actual} 分钟。\n奖励每日最多一次，跨日确认不补发往日奖励。")

    def _save_observation(self):
        self.records.save_observation(self.spontaneous.isChecked(), self.tried.isChecked(),
            self.explained.isChecked(), self.conflict.currentText(), self.minutes.value(), self.note.toPlainText())
        self.refresh()

    def _export(self):
        filename, _ = QFileDialog.getSaveFileName(self, "导出探索记录", "QuizLock-探索记录.json", "JSON (*.json)")
        if not filename:
            return
        data = dict(version=1, attempts=self.records.exploration_attempts,
                    topics=self.records.topic_progress, observations=self.records.exploration_observations)
        try:
            Path(filename).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(self, "导出未完成", str(exc))
