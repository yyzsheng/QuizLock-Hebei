from __future__ import annotations

from contextlib import ExitStack
from copy import deepcopy
from datetime import date, timedelta
import importlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import config
import records
import questions
from exploration_records import schedule
from exploration_tasks import TASKS, REVIEW_QUESTIONS
from exploration_engine import ExplorationEngine
from exploration_report import ExplorationReport
from question_bank import merge_questions, normalise_question, load_question_banks
from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtCore import pyqtSignal
from timer_widget import TimerWidget


class IsolatedRecordsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.patches = ExitStack()
        self.addCleanup(self.patches.close)
        self.patches.enter_context(patch.object(config, "APP_DATA_DIR", self.folder))
        self.patches.enter_context(patch.object(config, "CONFIG_FILE", self.folder / "config.json"))
        for name in ("STATE_FILE", "PROGRESS_FILE", "MISTAKES_FILE", "PAPER_ATTEMPTS_FILE"):
            self.patches.enter_context(patch.object(records, name, self.folder / (name + ".json")))
        self.cfg = config.Config()
        self.ledger = records.LearningRecords()
        self.widgets = []
        self.addCleanup(self._clean_widgets)

    def _clean_widgets(self):
        for widget in self.widgets:
            if hasattr(widget, "pause_session"):
                widget.pause_session()
            if hasattr(widget, "stop"):
                widget.stop()
            widget.hide()
            widget.deleteLater()
        self.app.processEvents()

    def engine(self):
        widget = ExplorationEngine(self.cfg, self.ledger)
        self.widgets.append(widget)
        return widget

    def complete(self, task=None):
        item = task or TASKS[4]
        row = self.ledger.start_exploration(item)
        self.ledger.update_exploration(row["id"], prediction="我的预测", reflection="我的发现")
        for q in item["checks"]:
            self.ledger.record_exploration_check(row["id"], q, q["answer"], "", False, True)
        return self.ledger.finish_exploration(row["id"], len(item["checks"]))

    def test_base_reward_parent_and_restart_are_separate(self):
        self.ledger.ensure_exploration_budget(60)
        self.ledger.ensure_exploration_budget(60)
        self.assertEqual(self.ledger.remaining_seconds, 3600)
        self.ledger.consume_screen_seconds(65)
        completed = self.complete()
        self.assertEqual(self.ledger.award_exploration(completed["id"]), 10)
        self.assertEqual(self.ledger.award_exploration(completed["id"]), 0)
        other = self.complete(TASKS[5])
        self.assertEqual(self.ledger.award_exploration(other["id"]), 0)
        self.ledger.parent_grant_minutes(7)
        restarted = records.LearningRecords()
        restarted.ensure_exploration_budget(60)
        self.assertEqual(restarted.remaining_seconds, 60 * 77 - 65)
        self.assertEqual(restarted.summary()["parent_grant_seconds"], 420)
        self.assertEqual(restarted.summary()["learning_reward_seconds"], 600)

    def test_rollover_does_not_carry_balance_or_yesterday_reward(self):
        row = self.complete()
        self.ledger.ensure_exploration_budget(60)
        self.ledger.award_exploration(row["id"])
        tomorrow = date.today() + timedelta(days=1)
        with patch("records.date") as clock, patch("exploration_records.date") as learning_clock:
            clock.today.return_value = tomorrow
            learning_clock.today.return_value = tomorrow
            self.ledger.ensure_exploration_budget(60)
            self.assertEqual(self.ledger.remaining_seconds, 3600)
            self.assertEqual(self.ledger.summary()["learning_reward_seconds"], 0)
            self.assertEqual(self.ledger.award_exploration(row["id"]), 0)

    def test_legacy_credit_migration_does_not_double_grant_base(self):
        records.STATE_FILE.write_text(json.dumps(dict(date=date.today().isoformat(),
            earned_seconds=90 * 60, used_seconds=30 * 60)), encoding="utf-8")
        self.ledger = records.LearningRecords()
        self.ledger.ensure_exploration_budget(60)
        self.assertEqual(self.ledger.remaining_seconds, 3600)
        self.assertEqual(self.ledger.summary()["legacy_reward_seconds"], 5400)
        self.assertEqual(self.ledger.summary()["base_seconds"], 0)
        self.assertEqual(self.ledger.award_exploration(self.complete()["id"]), 0)

    def test_pending_creative_requires_parent_and_late_approval_no_reward(self):
        row = self.complete(TASKS[0])
        self.assertEqual(row["status"], "pending_parent")
        self.assertEqual(self.ledger.award_exploration(row["id"]), 0)
        self.assertTrue(self.ledger.approve_exploration(row["id"]))
        self.assertFalse(self.ledger.approve_exploration(row["id"]))
        self.assertEqual(self.ledger.award_exploration(row["id"]), 10)
        late = self.complete(TASKS[1])
        self.ledger.approve_exploration(late["id"])
        with patch("records.date") as clock:
            clock.today.return_value = date.today() + timedelta(days=1)
            self.assertEqual(self.ledger.award_exploration(late["id"]), 0)

    def test_crash_between_completion_and_award_recovers_on_home(self):
        row = self.complete()
        self.assertFalse(self.ledger.summary()["exploration_reward_claimed"])
        self.ledger = records.LearningRecords()
        self.engine()
        self.assertEqual(self.ledger.summary()["learning_reward_seconds"], 600)
        self.engine().reset()
        self.assertEqual(self.ledger.summary()["learning_reward_seconds"], 600)

    def test_disabled_reward_does_not_stop_completion(self):
        row = self.complete()
        self.assertEqual(self.ledger.award_exploration(row["id"], 60, 0), 0)
        self.assertEqual(self.ledger.exploration_attempt(row["id"])["status"], "completed")
        self.assertEqual(self.ledger.remaining_seconds, 3600)

    def test_base_setting_change_takes_effect_next_day(self):
        self.ledger.ensure_exploration_budget(60)
        self.ledger.ensure_exploration_budget(0)
        self.assertEqual(self.ledger.summary()["base_limit_minutes"], 60)
        self.assertEqual(self.ledger.award_exploration(self.complete()["id"], 0, 10), 10)
        with patch("records.date") as clock:
            clock.today.return_value = date.today() + timedelta(days=1)
            self.ledger.ensure_exploration_budget(0)
            self.assertEqual(self.ledger.remaining_seconds, 0)
            self.assertEqual(self.ledger.summary()["base_limit_minutes"], 0)

    def test_family_weekday_weekend_schedule_and_today_top_up(self):
        self.cfg.family_weekday_minutes = 60
        self.cfg.family_weekend_minutes = 120
        self.cfg.family_extra_minutes = 40
        self.cfg.family_schedule_enabled = True
        self.assertEqual(self.cfg.exploration_base_minutes(date(2026, 10, 6)), 100)
        self.assertEqual(self.cfg.exploration_base_minutes(date(2026, 10, 10)), 160)
        self.ledger.ensure_exploration_budget(60)
        self.ledger.consume_screen_seconds(322)
        self.ledger.ensure_exploration_budget(100, allow_increase=True)
        self.ledger.ensure_exploration_budget(100, allow_increase=True)
        self.assertEqual(self.ledger.summary()["base_limit_minutes"], 100)
        self.assertEqual(self.ledger.earned_seconds, 100 * 60)
        self.assertEqual(self.ledger.remaining_seconds, 100 * 60 - 322)
        restarted = records.LearningRecords()
        restarted.ensure_exploration_budget(100, allow_increase=True)
        self.assertEqual(restarted.earned_seconds, 100 * 60)

    def test_family_schedule_never_retracts_today_and_rolls_over(self):
        self.ledger.ensure_exploration_budget(160)
        self.ledger.consume_screen_seconds(70 * 60)
        self.ledger.ensure_exploration_budget(100, allow_increase=True)
        self.assertEqual(self.ledger.summary()["base_limit_minutes"], 160)
        with patch("records.date") as clock:
            clock.today.return_value = date(2026, 10, 12)
            self.ledger.ensure_exploration_budget(100, allow_increase=True)
            self.assertEqual(self.ledger.summary()["base_limit_minutes"], 100)
            self.assertEqual(self.ledger.remaining_seconds, 100 * 60)

    def test_legacy_mode_does_not_receive_free_credit_from_hidden_widget(self):
        self.cfg.learning_mode = "legacy"
        self.engine()
        self.assertEqual(self.ledger.earned_seconds, 0)

    def test_due_review_selects_different_question_same_topic(self):
        row = self.complete()
        tomorrow = date.today() + timedelta(days=1)
        with patch("exploration_records.date") as clock:
            clock.today.return_value = tomorrow
            chosen = self.ledger.due_exploration_questions(REVIEW_QUESTIONS, 2)
        self.assertEqual(len(chosen), 2)
        self.assertTrue(all(q["question_id"].endswith("transfer") for q in chosen))
        self.assertEqual({q["topic"] for q in chosen}, {q["topic"] for q in TASKS[4]["checks"]})

    def test_legacy_mastered_records_without_due_date_are_not_lost(self):
        q = questions.QUESTIONS["grade_8_hebei"][0]
        self.ledger._progress["questions"][q["question_id"]] = dict(mastered=True, total_correct=12)
        self.assertIn(q, self.ledger.eligible_questions([q]))
        self.ledger.record_answer(q, q["answer"])
        self.assertEqual(self.ledger.progress_for(q)["total_correct"], 13)
        self.assertIn("next_review", self.ledger.progress_for(q))

    def test_ui_wrong_correction_and_scaffold_resume(self):
        ui = self.engine()
        ui._start(TASKS[4], include_reviews=False)
        ui.editor.setPlainText("我猜40秒")
        ui._next_step(1)
        ui._next_step(2)
        ui.editor.setPlainText("倍速越大，实际用时越短")
        ui._next_step(3)
        wrong = next(letter for letter in "ABCD" if letter != ui.question["answer"])
        ui.group.button("ABCD".index(wrong)).setChecked(True)
        ui._submit_answer()
        self.assertFalse(ui.session.get("answer_ready", False))
        session_id = ui.session["id"]
        ui.pause_session()
        ui._resume(session_id)
        self.assertEqual(ui.session["first_selected"], wrong)
        ui.group.button("ABCD".index(ui.question["answer"])).setChecked(True)
        ui._submit_answer()
        ui._accept_check()
        first = ui.session["answers"][0]
        self.assertFalse(first["independent"])
        self.assertTrue(first["corrected"])
        self.assertTrue(first["hint_used"])
        wrong = next(letter for letter in "ABCD" if letter != ui.question["answer"])
        ui.group.button("ABCD".index(wrong)).setChecked(True)
        ui._submit_answer()
        self.assertIn("先看小例子", ui.session["feedback"])
        ui.group.button("ABCD".index(wrong)).setChecked(True)
        ui._submit_answer()
        ui._accept_check()
        ui._finish()
        self.assertEqual(self.ledger.exploration_attempt(session_id)["status"], "completed")
        self.assertEqual(self.ledger.summary()["learning_reward_seconds"], 600)

    def test_hint_before_correct_answer_is_not_independent(self):
        ui = self.engine()
        ui._start(TASKS[4], include_reviews=False)
        ui._save(prediction="先猜", reflection="发现", step=3)
        ui._render()
        ui._hint()
        ui.group.button("ABCD".index(ui.question["answer"])).setChecked(True)
        ui._submit_answer()
        ui._accept_check()
        self.assertFalse(ui.session["answers"][0]["independent"])
        self.assertTrue(ui.session["answers"][0]["hint_used"])

    def test_report_escapes_child_text_and_updates_observations(self):
        row = self.complete(TASKS[0])
        self.ledger.update_exploration(row["id"], reflection="<img src=x>作品<script>bad</script>")
        report = ExplorationReport(self.cfg, self.ledger)
        self.widgets.append(report)
        self.assertIn("<script>bad</script>", report.viewer.toPlainText())
        self.assertTrue(report.approve.isEnabled())
        with patch("exploration_report.QMessageBox.information"):
            report._approve()
            report._approve()
        self.assertEqual(self.ledger.summary()["learning_reward_seconds"], 600)
        report.spontaneous.setChecked(True)
        report.note.setPlainText("能解释倍速和用时的关系")
        report._save_observation()
        report._save_observation()
        self.assertEqual(len(self.ledger.exploration_observations), 1)
        self.assertTrue(self.ledger.exploration_observations[date.today().isoformat()]["spontaneous"])

    def test_external_grade_eight_is_merged_into_actual_quiz(self):
        imported = normalise_question(dict(id="parent-grade8-new", grade_band="grade_8_hebei",
            subject="数学", difficulty="easy", question="新增测试题：3+2等于多少？",
            choices=["3", "4", "5", "6"], answer="C", topic="整数加法"))
        with patch("question_bank.load_question_banks", return_value=({"grade_8_hebei": [imported]}, [])):
            importlib.reload(questions)
            self.assertIn(imported, questions.QUESTIONS["grade_8_hebei"])
            from quiz_engine import QuizEngine
            with patch("quiz_engine.QUESTIONS", {"grade_8_hebei": [imported]}):
                ui = QuizEngine(self.cfg, self.ledger)
                ui._elapsed_timer.stop()
                self.widgets.append(ui)
                self.assertEqual(ui._paper_questions[0]["id"], "parent-grade8-new")
        importlib.reload(questions)

    def test_time_manager_unlock_warning_expiry_and_rollover(self):
        from main import ScreenTimeManager

        class FakeLock(QWidget):
            unlocked = pyqtSignal(int)
            question_reward_changed = pyqtSignal(int, str)
            budget_changed = pyqtSignal()
            settings_changed = pyqtSignal()

            def __init__(self):
                super().__init__()
                self.show_lock = MagicMock()
                self._exploration = MagicMock()

        lock = FakeLock()
        timer = TimerWidget()
        self.widgets.extend([lock, timer])
        tray = MagicMock()
        manager = ScreenTimeManager(self.cfg, self.ledger, lock, timer, tray,
                                    foreground=lambda: "quizlock-hebei.exe", secure_desktop=lambda: False)
        self.addCleanup(manager._calendar_timer.stop)
        timer.start()
        manager.lock_now()
        self.assertTrue(manager.is_locked)
        self.assertFalse(timer._timer.isActive())
        manager._on_unlocked(0)
        self.assertFalse(manager.is_locked)
        self.assertEqual(self.ledger.earned_seconds, 3600)
        self.ledger.consume_screen_seconds(3298)
        manager.refresh_settings()
        timer.last_elapsed_seconds = 3
        manager._on_tick(299)
        self.assertEqual(self.ledger.remaining_seconds, 299)
        self.assertIn("5分钟", tray.showMessage.call_args.args[1])
        timer.last_elapsed_seconds = 299
        manager._on_tick(0)
        manager._on_time_expired()
        self.assertTrue(manager.is_locked)
        tomorrow = date.today() + timedelta(days=1)
        with patch("main.date") as main_clock, patch("records.date") as record_clock:
            main_clock.today.return_value = tomorrow
            record_clock.today.return_value = tomorrow
            manager._check_day()
            self.assertEqual(self.ledger.remaining_seconds, 3600)
        manager._on_unlocked(-1)
        self.assertEqual(self.ledger.summary()["parent_grant_seconds"], self.cfg.reward_minutes * 60)

    def test_time_manager_charges_bypassed_lock_and_recovers_stopped_timer(self):
        from main import ScreenTimeManager

        class FakeLock(QWidget):
            unlocked = pyqtSignal(int)
            question_reward_changed = pyqtSignal(int, str)
            budget_changed = pyqtSignal()
            settings_changed = pyqtSignal()

            def __init__(self):
                super().__init__()
                self.show_lock = MagicMock()
                self._exploration = MagicMock()

        lock = FakeLock()
        timer = TimerWidget()
        self.widgets.extend([lock, timer])
        foreground = ["msedge.exe"]
        manager = ScreenTimeManager(
            self.cfg, self.ledger, lock, timer, MagicMock(),
            foreground=lambda: foreground[0], secure_desktop=lambda: False,
        )
        self.addCleanup(manager._calendar_timer.stop)
        timer.start()
        manager.lock_now()
        self.assertFalse(timer.is_counting)
        with patch.object(lock, "showFullScreen"), patch.object(lock, "raise_"), patch.object(lock, "activateWindow"):
            manager._watchdog_last_check -= 2
            manager._check_counting_health()
        self.assertEqual(self.ledger.used_seconds, 2)
        foreground[0] = "wpcmon.exe"
        manager._watchdog_last_check -= 2
        manager._check_counting_health()
        self.assertEqual(self.ledger.used_seconds, 2)
        manager._on_unlocked(0)
        timer.pause()
        self.assertFalse(timer.is_counting)
        manager._check_counting_health()
        self.assertTrue(timer.is_counting)

    def test_lock_screen_restores_audio_and_keyboard_when_leaving(self):
        from lock_screen import LockScreen
        with patch("lock_screen.SystemAudioMute") as audio, patch("lock_screen.keyboard_hook") as keys:
            lock = LockScreen(self.cfg, self.ledger)
            self.widgets.append(lock)
            lock._quiz._elapsed_timer.stop()
            with patch.object(lock, "showFullScreen"), patch.object(lock, "_show_secondary_blockers"):
                lock.show_lock()
            audio.return_value.mute_for_lock.assert_called_once()
            keys.lock.assert_called_once()
            signals = []
            lock.unlocked.connect(signals.append)
            lock._leave_exploration()
            self.assertEqual(signals, [0])
            audio.return_value.restore.assert_called_once()
            keys.unlock.assert_called_once()


class ContentAndScheduleTests(unittest.TestCase):
    def test_all_twelve_tasks_have_valid_distinct_transfer_questions(self):
        self.assertEqual(len(TASKS), 12)
        self.assertEqual(len({t["id"] for t in TASKS}), 12)
        self.assertEqual(len({q["question_id"] for q in REVIEW_QUESTIONS}), 48)
        for t in TASKS:
            self.assertEqual(len(t["checks"]), 2)
            for q in t["checks"]:
                self.assertEqual(len(set(q["choices"])), 4)
                self.assertIn(q["answer"], "ABCD")
                self.assertEqual(q["topic"], q["variant"]["topic"])
                self.assertNotEqual(q["question_id"], q["variant"]["question_id"])

    def test_spacing_only_advances_without_help_across_days(self):
        start = date(2026, 9, 1)
        p = schedule({}, True, start)
        self.assertEqual(p["next_review"], "2026-09-02")
        repeated = schedule(p, True, start)
        self.assertEqual(repeated["review_stage"], 0)
        p = schedule(p, True, start + timedelta(days=1))
        self.assertEqual(p["next_review"], "2026-09-05")
        p = schedule(p, True, start + timedelta(days=4))
        self.assertEqual(p["next_review"], "2026-09-12")
        p = schedule(p, True, start + timedelta(days=11))
        self.assertEqual(p["next_review"], "2026-09-26")
        p = schedule(p, False, start + timedelta(days=25))
        self.assertEqual(p["review_stage"], 0)
        self.assertEqual(p["highest_stage"], 3)
        self.assertEqual(p["independent_successes"], 4)

    def test_bank_overrides_keep_id_and_do_not_cross_grade(self):
        first = TASKS[4]["checks"][0]
        replacement = dict(first, question="家长修订的题目")
        merged = merge_questions([first], [replacement])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["question"], "家长修订的题目")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "a.json").write_text(json.dumps([first, dict(first, grade_band="grade_7_hebei")]), encoding="utf-8")
            banks, errors = load_question_banks([folder])
            self.assertFalse(errors)
            self.assertEqual(len(banks["grade_8_hebei"]), 1)
            self.assertEqual(len(banks["grade_7_hebei"]), 1)


if __name__ == "__main__":
    unittest.main()
