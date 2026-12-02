import json
from datetime import date, timedelta
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from study_gate import StudyGate, PASS_COUNT, COMPARATIVES, PAST, PRESENT, PREPOSITIONS


class StudyGateCoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "study_gate.json"
        self.day = date(2026, 12, 2)
        self.gate = StudyGate(self.path, lambda: self.day)

    def answer(self, subject, response=None, hint=False):
        self.gate.start(subject)
        q = self.gate.state["current"]
        if hint:
            self.gate.hint()
        result = self.gate.submit(q["answer"] if response is None else response)
        self.gate.retry()
        return result

    def test_pool_and_initial_questions(self):
        self.assertEqual([len(x) for x in (COMPARATIVES, PAST, PRESENT, PREPOSITIONS)], [40] * 4)
        slots = self.gate.state["slots"]
        self.assertEqual(len(slots), 16)
        self.assertEqual(len({s["question"]["id"] for s in slots}), 16)
        self.assertEqual(sum(s["subject"] == "英语" for s in slots), 8)
        self.assertEqual([s["question"]["id"] for s in slots],
                         [s["question"]["id"] for s in StudyGate(self.path, lambda: self.day).state["slots"]])

    def test_threshold_after_sixteen_and_no_time_requirement(self):
        for _ in range(8):
            self.answer("英语")
        self.assertFalse(self.gate.satisfied)
        for _ in range(8):
            self.answer("数学", response="wrong")
        self.assertTrue(self.gate.satisfied)
        self.assertEqual(sum(s["scored"] for s in self.gate.state["slots"]), PASS_COUNT)
        self.assertEqual(self.gate.subject_progress("英语")[2], 0)

    def test_six_correct_then_two_replacements(self):
        for _ in range(6):
            self.answer("英语")
        self.answer("英语", hint=True)
        self.answer("英语", response="wrong")
        for _ in range(8):
            self.answer("数学", response="wrong")
        self.assertFalse(self.gate.satisfied)
        original = self.gate.state["slots"][6]["question"]["id"]
        self.answer("英语")
        self.assertNotEqual(original, self.gate.state["slots"][6]["question"]["id"])
        self.assertFalse(self.gate.satisfied)
        self.answer("英语")
        self.assertTrue(self.gate.satisfied)

    def test_upgrade_and_next_day(self):
        old = dict(date=self.day.isoformat(), passed=["past"], completed_at="", events=[])
        self.path.write_text(json.dumps({"days": {self.day.isoformat(): old}}))
        gate = StudyGate(self.path, lambda: self.day)
        self.assertEqual(gate.state["previous_rule"], old)
        gate.approve_parent()
        self.assertTrue(gate.satisfied)
        self.day += timedelta(days=1)
        self.assertFalse(gate.satisfied)


if __name__ == "__main__":
    unittest.main()
