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
        for _ in range(8):
            gate.start(subject)
            gate.submit(gate.state["current"]["answer"])
            gate.retry()


from study_gate import PASS_COUNT, RULE_VERSION
from study_gate_widget import StudyGateWidget


class DailyGateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "study_gate.json"
        self.day = date(2026, 10, 10)
        self.gate = StudyGate(self.path, lambda: self.day)

    def answer(self, subject, correct=True, hint=False):
        self.gate.start(subject)
        q = self.gate.state["current"]
        if hint:
            self.gate.hint()
        result = self.gate.submit(q["answer"] if correct else "wrong")
        self.gate.retry()
        return result

    def test_sixteen_questions_before_threshold_and_restart(self):
        self.assertEqual(len(self.gate.state["slots"]), 16)
        self.assertEqual(sum(s["subject"] == "英语" for s in self.gate.state["slots"]), 8)
        for _ in range(8):
            self.assertTrue(self.answer("英语"))
        self.assertFalse(self.gate.satisfied)
        self.gate = StudyGate(self.path, lambda: self.day)
        for _ in range(8):
            self.answer("数学", correct=False)
        self.assertTrue(self.gate.satisfied)
        self.assertEqual(sum(s["scored"] for s in self.gate.state["slots"]), PASS_COUNT)
        self.assertEqual(self.gate.state["study_seconds"]["英语"], 0)

    def test_hint_and_wrong_answer_need_replacement(self):
        for _ in range(6):
            self.answer("英语")
        self.answer("英语", hint=True)
        self.answer("英语", correct=False)
        for _ in range(8):
            self.answer("数学", correct=False)
        self.assertFalse(self.gate.satisfied)
        old = self.gate.state["slots"][6]["question"]["id"]
        self.assertTrue(self.answer("英语"))
        self.assertNotEqual(old, self.gate.state["slots"][6]["question"]["id"])
        self.assertFalse(self.gate.satisfied)
        self.assertTrue(self.answer("英语"))
        self.assertTrue(self.gate.satisfied)

    def test_legacy_completion_and_upgrade(self):
        legacy = {"date": self.day.isoformat(), "passed": ["comparative"],
                  "parent_approved": False, "completed_at": "", "events": []}
        self.path.write_text(json.dumps({"version": 1, "days": {self.day.isoformat(): legacy}}))
        gate = StudyGate(self.path, lambda: self.day)
        self.assertEqual(gate.state["rule_version"], RULE_VERSION)
        self.assertEqual(gate.state["previous_rule"], legacy)
        self.assertFalse(gate.satisfied)
        self.assertEqual(len(gate.state["slots"]), 16)
        self.day += timedelta(days=1)
        self.assertFalse(gate.satisfied)

    def test_parent_approval_and_corrupt_file(self):
        self.gate.approve_parent()
        self.assertTrue(StudyGate(self.path, lambda: self.day).satisfied)
        self.day += timedelta(days=1)
        self.assertFalse(self.gate.satisfied)
        self.path.write_text("{bad")
        self.assertFalse(StudyGate(self.path, lambda: self.day).satisfied)

    def test_no_duplicate_initial_questions(self):
        ids = [s["question"]["id"] for s in self.gate.state["slots"]]
        self.assertEqual(len(ids), len(set(ids)))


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
             patch("study_gate_widget.os") as platform, \
             patch("family_audio_guard.child_console_active", return_value=True) as active, \
             patch("family_audio_guard.secure_desktop_active", return_value=False) as secure:
            platform.name = "nt"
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
