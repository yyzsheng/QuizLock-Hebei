import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import ExitStack
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QApplication, QWidget
import config
import records
from study_gate import StudyGate, TOPICS, SUBJECTS, make_question

def complete_gate(gate):
    for subject in SUBJECTS:
        while not gate.subject_satisfied(subject):
            gate.start(subject)
            for _ in range(300):
                gate.accrue(subject, 1)
            q = gate.state["current"]
            if q:
                gate.submit(q["answer"])

from study_gate_widget import StudyGateWidget


class DailyGateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "study_gate.json"
        self.day = date(2026, 10, 10)
        self.gate = StudyGate(self.path, lambda: self.day)

    def complete(self):
        complete_gate(self.gate)

    def test_ten_separate_topics_required_and_progress_survives_restart(self):
        self.gate.start("数学")
        self.gate.submit(self.gate.state["current"]["answer"])
        self.assertFalse(self.gate.satisfied)
        self.gate = StudyGate(self.path, lambda: self.day)
        self.assertEqual(len(self.gate.state["passed"]), 1)
        complete_gate(self.gate)
        self.assertTrue(self.gate.satisfied)
        self.assertEqual(len(set(self.gate.state["passed"])), 10)
        self.assertTrue(StudyGate(self.path, lambda: self.day).satisfied)

    def test_daily_gate_has_five_english_and_five_math_topics(self):
        self.assertEqual(len(TOPICS), 10)
        self.assertEqual(sum(topic[1] == "英语" for topic in TOPICS), 5)
        self.assertEqual(sum(topic[1] == "数学" for topic in TOPICS), 5)

    def test_wrong_answer_cannot_pass_by_copying_explanation(self):
        self.gate.start("数学")
        old = self.gate.state["current"]
        self.assertFalse(self.gate.submit("wrong"))
        self.assertFalse(self.gate.submit(old["answer"]))
        self.assertEqual(self.gate.state["passed"], [])
        self.gate = StudyGate(self.path, lambda: self.day)
        self.assertTrue(self.gate.state["needs_retry"])
        self.gate.retry()
        q = self.gate.state["current"]
        self.assertNotEqual(old["id"], q["id"])
        self.assertEqual(old["topic"], q["topic"])
        self.assertTrue(self.gate.submit(q["answer"]))
        self.assertFalse(self.gate.satisfied)

    def test_hint_requires_another_question_even_if_correct(self):
        self.gate.start("英语")
        self.gate.hint()
        self.gate = StudyGate(self.path, lambda: self.day)
        q = self.gate.state["current"]
        self.assertFalse(self.gate.submit(q["answer"]))
        self.gate.retry()
        self.assertNotEqual(q["id"], self.gate.state["current"]["id"])
        self.assertTrue(self.gate.submit(self.gate.state["current"]["answer"]))
        self.assertIn("提示1次", self.gate.report())

    def test_blank_and_duplicate_submission_do_not_advance(self):
        self.gate.start("英语")
        self.assertFalse(self.gate.submit("  "))
        self.assertEqual(len(self.gate.state["events"]), 0)
        answer = self.gate.state["current"]["answer"]
        self.gate.submit(answer.upper())
        self.assertFalse(self.gate.submit(answer))
        self.assertEqual(len(self.gate.state["passed"]), 1)

    def test_pass_and_parent_approval_expire_next_day(self):
        self.complete()
        self.assertTrue(self.gate.satisfied)
        self.day += timedelta(days=1)
        self.assertFalse(self.gate.satisfied)
        self.gate.approve_parent()
        self.assertTrue(self.gate.satisfied)
        self.assertEqual(self.gate.state["passed"], [])
        self.day += timedelta(days=1)
        self.assertFalse(self.gate.satisfied)
        self.assertEqual(len(self.gate.data["days"]), 3)

    def test_corrupt_file_does_not_unlock(self):
        for text in ("{bad", "[]", '{"days": []}'):
            self.path.write_text(text, encoding="utf-8")
            self.assertFalse(StudyGate(self.path).satisfied)

    def test_answers_and_each_subject_time_are_both_required(self):
        for subject in SUBJECTS:
            for _ in range(5):
                self.gate.start(subject)
                self.gate.submit(self.gate.state["current"]["answer"])
        self.assertFalse(self.gate.satisfied)
        self.gate.start("英语")
        self.assertTrue(self.gate.state["current"]["practice_only"])
        for _ in range(300):
            self.gate.accrue("数学", 1)  # Cannot transfer time between subjects.
            self.gate.accrue("英语", 1)
        self.assertTrue(self.gate.subject_satisfied("英语"))
        self.assertEqual(self.gate.subject_progress("数学")[2], 0)
        self.assertFalse(self.gate.satisfied)
        self.assertIsNone(self.gate.state["current"])
        self.gate.start("数学")
        self.gate.submit("wrong")
        for _ in range(300):
            self.gate.accrue("数学", 1)  # Reading extra practice feedback is allowed.
        self.assertTrue(self.gate.satisfied)
        self.assertEqual(len(self.gate.state["passed"]), 10)
        self.assertTrue(StudyGate(self.path, lambda: self.day).satisfied)

    def test_time_alone_cannot_pass_and_gaps_are_not_counted(self):
        self.gate.accrue("英语", 1)  # No question open.
        self.gate.start("英语")
        for bad in (0, -1, 30, float("inf"), float("nan")):
            self.gate.accrue("英语", bad)
        self.assertEqual(self.gate.subject_progress("英语")[2], 0)
        for _ in range(400):
            self.gate.accrue("英语", 1)
        self.assertEqual(self.gate.subject_progress("英语")[2], 300)
        self.assertFalse(self.gate.satisfied)
        self.assertFalse(self.gate.subject_satisfied("英语"))
        self.day += timedelta(days=1)
        self.assertEqual(self.gate.subject_progress("英语")[2], 0)

    def test_old_progress_and_parent_approval_are_preserved(self):
        old = dict(date=self.day.isoformat(), passed=[t[0] for t in TOPICS[:8]],
                   current=None, events=[], parent_approved=False, completed_at="old")
        self.path.write_text(json.dumps({"version": 1, "days": {self.day.isoformat(): old}}), encoding="utf-8")
        gate = StudyGate(self.path, lambda: self.day)
        self.assertEqual(len(gate.state["passed"]), 8)
        self.assertEqual(gate.subject_progress("数学")[2], 0)
        self.assertFalse(gate.satisfied)
        gate.approve_parent()
        self.assertTrue(StudyGate(self.path, lambda: self.day).satisfied)

    def test_generated_transfer_questions_and_numeric_forms(self):
        for topic, *_ in TOPICS:
            old = make_question(topic)
            for _ in range(40):
                new = make_question(topic, old["id"])
                self.assertNotEqual(old["id"], new["id"])
                self.assertTrue(new["hint"] and new["explanation"])
                if topic == "equation":
                    _, a, b, c = new["id"].split(":")
                    self.assertEqual(int(a) * int(new["answer"]) + int(b), int(c))
                elif topic == "triangle":
                    _, a, b = new["id"].split(":")
                    self.assertEqual(int(a) + int(b) + int(new["answer"]), 180)
                elif topic == "linear_function":
                    _, a, b, x = new["id"].split(":")
                    self.assertEqual(int(a) * int(x) + int(b), int(new["answer"]))
                elif topic == "pythagorean":
                    _, a, b, c, missing = new["id"].split(":")
                    expected = {"a": int(a), "b": int(b), "c": int(c)}[missing]
                    self.assertEqual(int(new["answer"]), expected)
                    self.assertEqual(int(a) ** 2 + int(b) ** 2, int(c) ** 2)
                old = new
        self.gate.start("数学")
        self.assertTrue(self.gate.submit(self.gate.state["current"]["answer"] + ".0"))


class GateIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.patches = ExitStack()
        self.addCleanup(self.patches.close)
        for key in ("APP_DATA_DIR", "CONFIG_FILE"):
            self.patches.enter_context(patch.object(config, key, self.folder if key == "APP_DATA_DIR" else self.folder / "config.json"))
        for key in ("STATE_FILE", "MISTAKES_FILE", "PAPER_ATTEMPTS_FILE", "PROGRESS_FILE"):
            self.patches.enter_context(patch.object(records, key, self.folder / (key + ".json")))
        self.cfg, self.ledger = config.Config(), records.LearningRecords()
        self.cfg.study_gate_enabled = True
        self.widgets = []
        self.addCleanup(self.cleanup_widgets)

    def cleanup_widgets(self):
        for widget in self.widgets:
            widget.hide()
            widget.deleteLater()
        self.app.processEvents()

    def test_optional_switch_persists_and_legacy_is_unaffected(self):
        self.cfg.save()
        self.assertTrue(config.Config().study_gate_enabled)
        self.cfg.learning_mode = "legacy"
        self.assertFalse(self.cfg.study_gate_enabled)

    def test_intro_pause_and_resume_cannot_unlock(self):
        self.ledger.ensure_exploration_budget(100)
        ui = StudyGateWidget(self.ledger)
        self.widgets.append(ui)
        signals = []
        ui.leave_requested.connect(lambda: signals.append(True))
        ui.start("数学")
        q = ui.gate.state["current"]
        ui.pause()
        ui.resume()
        self.assertEqual(ui.gate.state["current"], q)
        self.assertEqual(signals, [])
        self.assertEqual(self.ledger.remaining_seconds, 6000)

    def test_widget_timer_excludes_pause_hidden_background_sleep_and_rollover(self):
        ui = StudyGateWidget(self.ledger)
        self.widgets.append(ui)
        ui._study_timer.stop()
        ui.start("英语")
        clock = 0
        def tick(delta=1):
            nonlocal clock
            clock += delta
            with patch("study_gate_widget.time.monotonic", return_value=clock):
                ui._tick()
        with patch.object(ui, "_eligible", return_value=True):
            tick(); tick()
            self.assertEqual(ui.gate.subject_progress("英语")[2], 1)
            tick(600)  # Sleep or stalled event loop must not add elapsed wall time.
            self.assertEqual(ui.gate.subject_progress("英语")[2], 1)
            ui.pause()
            with patch.object(ui, "_eligible", return_value=False):
                tick(); tick()
            ui.resume(); tick(); tick()
            self.assertEqual(ui.gate.subject_progress("英语")[2], 2)
            with patch.object(ui, "_eligible", return_value=False):
                tick(); tick()
            tick(); tick()
            self.assertEqual(ui.gate.subject_progress("英语")[2], 3)
            ui.gate.flush()
            self.assertEqual(StudyGate(ui.gate.path).subject_progress("英语")[2], 3)
            ui.gate.today = lambda: date.today() + timedelta(days=1)
            tick()
            self.assertEqual(ui.gate.subject_progress("英语")[2], 0)
            self.assertIsNone(ui.gate.state["current"])

    def test_widget_eligibility_checks_session_secure_desktop_and_modal(self):
        ui = StudyGateWidget(self.ledger)
        self.widgets.append(ui)
        self.assertFalse(ui._eligible())  # Hidden.
        with patch.object(ui, "isVisible", return_value=True), patch.object(ui, "isActiveWindow", return_value=True), \
             patch("study_gate_widget.QApplication.activeModalWidget", return_value=None), \
             patch("family_audio_guard.child_console_active", return_value=True) as active, \
             patch("family_audio_guard.secure_desktop_active", return_value=False) as secure:
            self.assertTrue(ui._eligible())
            ui.paused = True
            self.assertFalse(ui._eligible())
            ui.paused = False
            secure.return_value = True
            self.assertFalse(ui._eligible())
            secure.return_value = False
            active.return_value = False
            self.assertFalse(ui._eligible())
            active.return_value = True
            with patch("study_gate_widget.QApplication.activeModalWidget", return_value=object()):
                self.assertFalse(ui._eligible())
            with patch.object(ui, "isActiveWindow", return_value=False):
                self.assertFalse(ui._eligible())

    def test_lock_denies_all_normal_unlock_paths_until_passed(self):
        from lock_screen import LockScreen
        self.ledger.ensure_exploration_budget(100)
        with patch("lock_screen.SystemAudioMute") as audio, patch("lock_screen.keyboard_hook"):
            lock = LockScreen(self.cfg, self.ledger)
            self.widgets.append(lock)
            lock._quiz._elapsed_timer.stop()
            emitted = []
            lock.unlocked.connect(emitted.append)
            with patch.object(lock, "showFullScreen"), patch.object(lock, "_show_secondary_blockers"):
                lock.show_lock()
            self.assertIs(lock._stack.currentWidget(), lock._study_gate)
            lock._leave_exploration()
            lock._on_quiz_passed(15)
            self.assertEqual(emitted, [])
            audio.return_value.restore.assert_not_called()
            self.ledger.study_gate.approve_parent()
            lock._leave_exploration()
            self.assertEqual(emitted, [0])
            self.assertEqual(self.ledger.remaining_seconds, 6000)

    def test_manager_enforces_start_restart_rollover_and_no_new_credit(self):
        from main import ScreenTimeManager
        from timer_widget import TimerWidget

        class FakeLock(QWidget):
            unlocked = pyqtSignal(int)
            question_reward_changed = pyqtSignal(int, str)
            budget_changed = pyqtSignal()
            settings_changed = pyqtSignal()

            def __init__(self):
                super().__init__()
                self.show_lock = MagicMock()
                self._exploration = MagicMock()

        lock, timer = FakeLock(), TimerWidget()
        self.widgets.extend([lock, timer])
        self.addCleanup(timer.stop)
        manager = ScreenTimeManager(self.cfg, self.ledger, lock, timer, MagicMock(),
            foreground=lambda: "quizlock-hebei.exe", secure_desktop=lambda: False)
        self.addCleanup(manager._calendar_timer.stop)
        self.cfg.lock_on_startup = False
        manager.start()
        self.assertTrue(manager.is_locked)
        manager._on_unlocked(0)
        self.assertTrue(manager.is_locked)
        before = self.ledger.earned_seconds
        complete_gate(self.ledger.study_gate)
        manager._on_unlocked(0)
        self.assertFalse(manager.is_locked)
        self.assertEqual(before, self.ledger.earned_seconds)
        self.assertTrue(timer.is_counting)
        self.ledger.consume_screen_seconds(self.ledger.remaining_seconds)
        manager.lock_now()
        manager._on_unlocked(0)
        self.assertTrue(manager.is_locked)
        self.assertTrue(self.ledger.study_gate.satisfied)
        tomorrow = date.today() + timedelta(days=1)
        self.ledger.study_gate.today = lambda: tomorrow
        with patch("main.date") as main_date, patch("records.date") as record_date:
            main_date.today.return_value = tomorrow
            record_date.today.return_value = tomorrow
            manager._check_day()
            self.assertFalse(self.ledger.study_gate.satisfied)
            self.assertTrue(manager.is_locked)
            manager._on_unlocked(0)
            self.assertTrue(manager.is_locked)
            manager._on_unlocked(-1)
            self.assertFalse(manager.is_locked)
            self.assertTrue(self.ledger.study_gate.state["parent_approved"])
            self.assertEqual(self.ledger.summary()["parent_grant_seconds"], self.cfg.reward_minutes * 60)


if __name__ == "__main__":
    unittest.main()
