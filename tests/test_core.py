from __future__ import annotations

import os
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import config
import records
import question_bank
from PyQt6.QtWidgets import QApplication
from admin_panel import StudyReportDialog
from audio_control import SystemAudioMute
from questions import PLACEMENT_QUESTIONS, QUESTIONS
from quiz_engine import QuizEngine


class QuestionBankTests(unittest.TestCase):
    def test_grade_seven_bank_has_requested_content(self) -> None:
        bank = QUESTIONS["grade_7_hebei"]
        self.assertEqual(sum(q["subject"] == "数学" for q in bank), 150)
        self.assertEqual(sum(q["subject"] == "英语" for q in bank), 150)
        self.assertEqual(sum(q["subject"] == "四大名著" for q in bank), 200)
        self.assertEqual(
            sum("TAL-SCQ5K" in q.get("source", "") for q in bank), 100
        )
        self.assertEqual(
            sum("MathBench" in q.get("source", "") for q in bank), 50
        )
        self.assertEqual(len(PLACEMENT_QUESTIONS), 20)
        self.assertEqual(len({q["question_id"] for q in bank}), len(bank))
        for item in bank + PLACEMENT_QUESTIONS:
            self.assertEqual(len(item["choices"]), 4)
            self.assertIn(item["answer"], "ABCD")
            self.assertTrue(item["explanation"].strip())

    def test_external_jsonl_bank_is_discovered_and_normalised(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            row = {
                "id": "parent-added-001",
                "grade_band": "grade_7_hebei",
                "subject": "数学",
                "difficulty": "easy",
                "question": "家长新增题：1+1等于多少？",
                "choices": ["1", "2", "3", "4"],
                "answer": "B",
                "explanation": "1+1=2。",
            }
            (folder / "new.jsonl").write_text(
                json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            banks, errors = question_bank.load_question_banks([folder])
            self.assertEqual(errors, [])
            self.assertEqual(banks["grade_7_hebei"][0]["choices"][1], "B. 2")
            self.assertEqual(banks["grade_7_hebei"][0]["question_id"], "parent-added-001")

    def test_grade_eight_bank_is_balanced_and_complete(self) -> None:
        bank = QUESTIONS["grade_8_hebei"]
        math_count = sum(q["subject"] == "数学" for q in bank)
        english_count = sum(q["subject"] == "英语" for q in bank)
        classics = [q for q in bank if q["subject"] == "四大名著"]
        self.assertGreaterEqual(math_count, 40)
        self.assertGreaterEqual(english_count, 40)
        self.assertEqual(len(classics), 200)
        self.assertEqual(
            {work: sum(q.get("work") == work for q in classics) for work in {
                "《三国演义》", "《水浒传》", "《西游记》", "《红楼梦》"
            }},
            {"《三国演义》": 50, "《水浒传》": 50, "《西游记》": 50, "《红楼梦》": 50},
        )
        for item in classics:
            self.assertTrue(item["source"].startswith("https://zh.wikisource.org/"))
        for subject in ("数学", "英语", "四大名著"):
            levels = {q["difficulty"] for q in bank if q["subject"] == subject}
            self.assertEqual(levels, {"easy", "moderate", "difficult"})
        for item in bank:
            self.assertEqual(len(item["choices"]), 4)
            choice_values = [choice.split(". ", 1)[1] for choice in item["choices"]]
            self.assertEqual(len(set(choice_values)), 4)
            self.assertIn(item["answer"], "ABCD")
            self.assertIn(item["difficulty"], {"easy", "moderate", "difficult"})
            self.assertTrue(item["explanation"].strip())
            answer_index = "ABCD".index(item["answer"])
            self.assertTrue(item["choices"][answer_index].startswith(item["answer"] + "."))
        questions = [item["question"] for item in bank]
        self.assertEqual(len(questions), len(set(questions)))

    def test_default_twenty_question_subject_ratio(self) -> None:
        pattern = QuizEngine.SUBJECT_PATTERN * 4
        self.assertEqual(pattern.count("数学"), 8)
        self.assertEqual(pattern.count("英语"), 8)
        self.assertEqual(pattern.count("四大名著"), 4)


class ConfigTests(unittest.TestCase):
    def test_password_is_hashed_and_can_be_changed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            with patch.object(config, "APP_DATA_DIR", app_dir), patch.object(
                config, "CONFIG_FILE", app_dir / "config.json"
            ):
                cfg = config.Config()
                self.assertEqual(cfg.grade_band, "grade_8_hebei")
                self.assertEqual(cfg.learning_mode, "exploration")
                self.assertTrue(cfg.verify_password(config.DEFAULT_ADMIN_PASSWORD))
                text = (app_dir / "config.json").read_text(encoding="utf-8")
                self.assertNotIn('"admin_password"', text)
                cfg.set_password("father-2026")
                cfg.save()
                self.assertTrue(cfg.verify_password("father-2026"))
                self.assertFalse(cfg.verify_password(config.DEFAULT_ADMIN_PASSWORD))

    def test_old_installation_preserves_selected_grade(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            config_file = app_dir / "config.json"
            with patch.object(config, "APP_DATA_DIR", app_dir), patch.object(
                config, "CONFIG_FILE", config_file
            ):
                first = config.Config()
                stored = json.loads(config_file.read_text(encoding="utf-8"))
                stored["grade_band"] = "grade_8_hebei"
                stored.pop("content_version", None)
                stored.pop("learning_mode", None)
                config_file.write_text(json.dumps(stored), encoding="utf-8")

                migrated = config.Config()
                self.assertEqual(migrated.grade_band, "grade_8_hebei")
                self.assertEqual(migrated.learning_mode, "legacy")
                saved = json.loads(config_file.read_text(encoding="utf-8"))
                self.assertEqual(saved["content_version"], 3)


class AudioMuteTests(unittest.TestCase):
    class FakeEndpoint:
        def __init__(self, muted: bool) -> None:
            self.muted = muted
            self.calls: list[int] = []

        def GetMute(self) -> int:
            return int(self.muted)

        def SetMute(self, value: int, context) -> None:
            self.calls.append(value)
            self.muted = bool(value)

    def test_mutes_and_restores_unmuted_computer(self) -> None:
        endpoint = self.FakeEndpoint(False)
        control = SystemAudioMute(lambda: endpoint)
        self.assertTrue(control.mute_for_lock())
        self.assertTrue(endpoint.muted)
        # 重复进入锁屏不能把“原来未静音”覆盖成“原来已静音”。
        self.assertTrue(control.mute_for_lock())
        self.assertTrue(control.restore())
        self.assertFalse(endpoint.muted)
        self.assertEqual(endpoint.calls, [1, 0])

    def test_keeps_originally_muted_computer_muted(self) -> None:
        endpoint = self.FakeEndpoint(True)
        control = SystemAudioMute(lambda: endpoint)
        self.assertTrue(control.mute_for_lock())
        self.assertTrue(control.restore())
        self.assertTrue(endpoint.muted)

    def test_reasserts_mute_if_windows_unmutes_during_lock(self) -> None:
        endpoint = self.FakeEndpoint(False)
        control = SystemAudioMute(lambda: endpoint)
        self.assertTrue(control.mute_for_lock())
        endpoint.muted = False
        self.assertTrue(control.mute_for_lock())
        self.assertTrue(endpoint.muted)
        self.assertTrue(control.restore())
        self.assertFalse(endpoint.muted)
        self.assertEqual(endpoint.calls, [1, 1, 0])

    def test_audio_failure_does_not_raise(self) -> None:
        def broken_endpoint():
            raise RuntimeError("no audio device")

        control = SystemAudioMute(broken_endpoint)
        self.assertFalse(control.mute_for_lock())
        self.assertFalse(control.active)
        self.assertIn("no audio device", control.last_error)


class LearningRecordTests(unittest.TestCase):
    def test_daily_cap_restart_and_mistake_book(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            with patch.object(records, "STATE_FILE", app_dir / "state.json"), patch.object(
                records, "MISTAKES_FILE", app_dir / "mistakes.json"
            ), patch.object(
                records, "PAPER_ATTEMPTS_FILE", app_dir / "paper_attempts.json"
            ), patch.object(
                records, "PROGRESS_FILE", app_dir / "question_progress.json"
            ):
                ledger = records.LearningRecords()
                self.assertEqual(ledger.award_minutes(15, 120), 15)
                ledger.consume_screen_seconds(60)
                ledger.flush(force=True)
                self.assertEqual(ledger.remaining_seconds, 14 * 60)

                sample = QUESTIONS["grade_8_hebei"][0]
                wrong = next(letter for letter in "ABCD" if letter != sample["answer"])
                self.assertFalse(ledger.record_answer(sample, wrong))
                self.assertEqual(len(ledger.mistakes), 1)

                restarted = records.LearningRecords()
                self.assertEqual(restarted.remaining_seconds, 14 * 60)
                self.assertEqual(restarted.summary()["answers"], 1)
                self.assertEqual(restarted.award_minutes(200, 120), 105)
                self.assertEqual(restarted.available_award_minutes(120), 0)

    def test_complete_paper_attempt_is_saved_with_subject_details(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            with patch.object(records, "STATE_FILE", app_dir / "state.json"), patch.object(
                records, "MISTAKES_FILE", app_dir / "mistakes.json"
            ), patch.object(
                records, "PAPER_ATTEMPTS_FILE", app_dir / "paper_attempts.json"
            ), patch.object(
                records, "PROGRESS_FILE", app_dir / "question_progress.json"
            ):
                ledger = records.LearningRecords()
                questions = QUESTIONS["grade_8_hebei"][:5]
                selections = [item["answer"] for item in questions]
                selections[0] = next(
                    letter for letter in "ABCD" if letter != questions[0]["answer"]
                )
                attempt = ledger.record_paper(questions, selections, 125, 80)

                self.assertEqual(attempt["total"], 5)
                self.assertEqual(attempt["correct"], 4)
                self.assertEqual(attempt["accuracy"], 80.0)
                self.assertTrue(attempt["passed"])
                self.assertEqual(len(attempt["answers"]), 5)
                self.assertEqual(len(ledger.mistakes), 1)
                self.assertEqual(ledger.summary()["challenges_passed"], 1)

                restarted = records.LearningRecords()
                self.assertEqual(len(restarted.paper_attempts), 1)
                self.assertEqual(restarted.paper_attempts[0]["duration_seconds"], 125)
                self.assertEqual(restarted.summary()["answers"], 5)

    def test_five_correct_answers_master_question_and_wrong_resets_streak(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            with patch.object(records, "STATE_FILE", app_dir / "state.json"), patch.object(
                records, "MISTAKES_FILE", app_dir / "mistakes.json"
            ), patch.object(
                records, "PAPER_ATTEMPTS_FILE", app_dir / "paper_attempts.json"
            ), patch.object(
                records, "PROGRESS_FILE", app_dir / "question_progress.json"
            ):
                ledger = records.LearningRecords()
                question = QUESTIONS["grade_7_hebei"][0]
                wrong = next(letter for letter in "ABCD" if letter != question["answer"])
                for _ in range(4):
                    ledger.record_answer(question, question["answer"])
                self.assertFalse(ledger.is_mastered(question))
                ledger.record_answer(question, wrong)
                self.assertEqual(ledger.progress_for(question)["correct_streak"], 0)
                for _ in range(5):
                    ledger.record_answer(question, question["answer"])
                self.assertTrue(ledger.is_mastered(question))
                self.assertNotIn(question, ledger.eligible_questions([question]))
                restarted = records.LearningRecords()
                self.assertTrue(restarted.is_mastered(question))


class PaperInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_whole_paper_requires_all_answers_and_appears_in_parent_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            with patch.object(config, "APP_DATA_DIR", app_dir), patch.object(
                config, "CONFIG_FILE", app_dir / "config.json"
            ), patch.object(records, "STATE_FILE", app_dir / "state.json"), patch.object(
                records, "MISTAKES_FILE", app_dir / "mistakes.json"
            ), patch.object(
                records, "PAPER_ATTEMPTS_FILE", app_dir / "paper_attempts.json"
            ), patch.object(
                records, "PROGRESS_FILE", app_dir / "question_progress.json"
            ):
                cfg = config.Config()
                cfg.challenge_questions = 5
                cfg.grade_band = "grade_7_hebei"
                cfg.minimum_accuracy = 80
                cfg.save()
                ledger = records.LearningRecords()
                engine = QuizEngine(cfg, ledger)

                self.assertEqual(len(engine._paper_questions), 20)
                self.assertTrue(all(q.get("kind") == "placement" for q in engine._paper_questions))
                engine._submit_paper()
                self.assertFalse(engine._submitted)
                self.assertEqual(len(ledger.paper_attempts), 0)

                for question, group in zip(engine._paper_questions, engine._answer_groups):
                    group.button(ord(question["answer"])).setChecked(True)
                engine._submit_paper()

                self.assertTrue(engine._submitted)
                self.assertTrue(engine._passed)
                self.assertEqual(len(ledger.paper_attempts), 1)
                self.assertTrue(all(not label.isHidden() for label in engine._feedback_labels))
                self.assertIn("领取", engine._action_button.text())

                report = StudyReportDialog(ledger)
                self.assertEqual(report._paper_list.count(), 1)
                self.assertIn("每题作答明细", report._paper_viewer.toPlainText())
                engine._elapsed_timer.stop()


if __name__ == "__main__":
    unittest.main()
