import json
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PyQt6.QtWidgets import QApplication, QLabel
import config
import records
from admin_panel import AdminPanel, StudyReportDialog
from audio_control import SharedAudioMute
from exploration_tasks import TASKS
from lock_screen import LockScreen
from questions import QUESTIONS
from timer_widget import TimerWidget


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        for module, name, file in [(config, "CONFIG_FILE", "config.json"),
                                   (records, "STATE_FILE", "daily_state.json")]:
            change = patch.object(module, name, self.path / file)
            change.start()
            self.addCleanup(change.stop)
        self.cfg = config.Config()
        self.r = records.LearningRecords()

    def test_config_and_ledger_recovery(self):
        self.cfg.set_password("sample-custom")
        self.cfg.study_gate_enabled = self.cfg.start_with_windows = True
        self.cfg.save()
        self.r.ensure_exploration_budget(100)
        self.r.consume_screen_seconds(1800)
        config.CONFIG_FILE.write_text("{")
        records.STATE_FILE.write_text("{}")
        restored = config.Config()
        self.assertTrue(restored.verify_password("sample-custom"))
        self.assertTrue(restored.start_with_windows and restored.study_gate_enabled)
        self.assertEqual(records.LearningRecords().remaining_seconds, 4200)
        self.assertEqual(len(list(self.path.glob("*.damaged"))), 2)
        config.CONFIG_FILE.write_text("{")
        config.CONFIG_FILE.with_suffix(".bak").write_text("{")
        with self.assertRaises(ValueError):
            config.Config()
        self.assertEqual(config.CONFIG_FILE.read_text(), "{")

    def test_mode_roundtrip(self):
        self.cfg.study_gate_enabled = True
        for mode in ("legacy", "exploration"):
            panel = AdminPanel(self.cfg, self.r)
            panel._mode_combo.setCurrentIndex(panel._mode_combo.findData(mode))
            panel._save_and_accept()
            self.cfg = config.Config()
        self.assertTrue(self.cfg.study_gate_enabled)

    def test_questions(self):
        bank = {q["question"]: q for q in QUESTIONS["grade_8_hebei"]}
        self.assertEqual(bank["16的算术平方根是？"]["answer"], "C")
        self.assertEqual(next(q["answer"] for s,q in bank.items() if s.startswith("Only ___ students")), "A")

    def test_overlapping_audio(self):
        for initial in (False, True):
            for reverse in (True, False):
                endpoint = MagicMock()
                endpoint.GetMute.return_value = initial
                endpoint.SetMute.side_effect = lambda value, _: setattr(endpoint.GetMute, "return_value", bool(value))
                a,b = [SharedAudioMute(self.path, lambda: endpoint) for _ in range(2)]
                self.assertTrue(a.mute_for_lock() and b.mute_for_lock())
                if reverse:
                    a,b = b,a
                self.assertTrue(a.restore())
                self.assertTrue(endpoint.GetMute())
                self.assertTrue(b.restore())
                self.assertEqual(endpoint.GetMute(), initial)

    def test_reward_before_top_up(self):
        self.r.ensure_exploration_budget(60)
        session = self.r.start_exploration(TASKS[4])["id"]
        self.r.update_exploration(session, prediction="p", reflection="r")
        for q in TASKS[4]["checks"]:
            self.r.record_exploration_check(session, q, q["answer"], "", False)
        self.r.finish_exploration(session, 2)
        self.r.award_exploration(session)
        self.r.ensure_exploration_budget(100, allow_increase=True)
        self.assertEqual(self.r.remaining_seconds, 6600)

    def test_late_approval_legacy(self):
        self.cfg.learning_mode = "legacy"
        sid = self.r.start_exploration(TASKS[0])["id"]
        self.r.update_exploration(sid, prediction="p", reflection="r")
        self.r.finish_exploration(sid, 0)
        with patch("records.date") as clock, patch("exploration_report.QMessageBox.information"):
            clock.today.return_value = date.today() + timedelta(days=1)
            report = StudyReportDialog(self.r, config=self.cfg)
            report._exploration_report.approve.click()
            self.assertEqual(self.r.exploration_attempt(sid)["status"], "completed")
            self.assertEqual(self.r.earned_seconds, 0)

    def test_gate_feedback_and_exploration(self):
        self.cfg.study_gate_enabled = True
        screen = LockScreen(self.cfg, self.r)
        gate = self.r.study_gate
        for i in range(16):
            gate.start("英语" if i < 8 else "数学")
            gate.submit(gate.state["current"]["answer"] if i < 8 else "wrong")
            if i < 15:
                gate.retry()
        self.r.consume_screen_seconds(self.r.remaining_seconds)
        ui = screen._study_gate
        ui.reset()
        self.assertTrue(any(gate.state["feedback"] in x.text() for x in ui.findChildren(QLabel)))
        ui.explore_requested.emit()
        self.assertIs(screen._stack.currentWidget(), screen._exploration)
        report = StudyReportDialog(self.r, config=self.cfg)
        self.assertIn("提交 16/16", report._summary.text())

    def test_midnight_and_session(self):
        from main import ScreenTimeManager
        screen = LockScreen(self.cfg, self.r)
        timer = TimerWidget()
        manager = ScreenTimeManager(self.cfg, self.r, screen, timer, MagicMock(),
                                    lambda: "LockApp.exe", lambda: True, lambda: True)
        manager._calendar_timer.stop()
        timer.start()
        self.addCleanup(timer.stop)
        timer.last_elapsed_seconds = 60
        manager._on_tick(3540)
        self.assertEqual(self.r.used_seconds, 0)
        manager._secure_desktop = lambda: False
        manager._foreground = lambda: "edge.exe"
        with patch("records.date") as rd, patch("main.date") as md, patch("timer_widget._clock", return_value=timer._last_tick+7200):
            md.today.return_value = rd.today.return_value = date.today()+timedelta(days=1)
            timer._tick()
            self.assertEqual(self.r.remaining_seconds, 3600)
            self.cfg.learning_mode = "legacy"
            manager._locked = True
            md.today.return_value = rd.today.return_value = date.today()+timedelta(days=2)
            with patch.object(screen, "show_lock") as show:
                manager._check_day()
                show.assert_called_once()
