"""本地学习记录、错题本和每日屏幕时间账本。"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

from config import APP_DATA_DIR
from question_bank import question_id


STATE_FILE = APP_DATA_DIR / "daily_state.json"
MISTAKES_FILE = APP_DATA_DIR / "mistakes.json"
PAPER_ATTEMPTS_FILE = APP_DATA_DIR / "paper_attempts.json"
PROGRESS_FILE = APP_DATA_DIR / "question_progress.json"
MASTERY_STREAK = 5


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    tmp.replace(path)


def _read_json(path: Path, default: Any) -> Any:
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return default


class LearningRecords:
    def __init__(self) -> None:
        self._state: dict[str, Any] = _read_json(STATE_FILE, {})
        self._mistakes: list[dict[str, Any]] = _read_json(MISTAKES_FILE, [])
        if not isinstance(self._mistakes, list):
            self._mistakes = []
        self._paper_attempts: list[dict[str, Any]] = _read_json(PAPER_ATTEMPTS_FILE, [])
        if not isinstance(self._paper_attempts, list):
            self._paper_attempts = []
        self._progress: dict[str, Any] = _read_json(PROGRESS_FILE, {})
        if not isinstance(self._progress, dict):
            self._progress = {}
        self._progress.setdefault("version", 1)
        self._progress.setdefault("placement_completed", False)
        if not isinstance(self._progress.get("questions"), dict):
            self._progress["questions"] = {}
        self._dirty_seconds = 0
        self._ensure_today()

    @staticmethod
    def _blank_state() -> dict[str, Any]:
        return {
            "date": date.today().isoformat(),
            "earned_seconds": 0,
            "used_seconds": 0,
            "answers": 0,
            "correct": 0,
            "challenges_passed": 0,
            "challenges_failed": 0,
            "parent_grants": 0,
        }

    def _ensure_today(self) -> None:
        if self._state.get("date") != date.today().isoformat():
            self._state = self._blank_state()
            self.flush(force=True)
        else:
            blank = self._blank_state()
            for key, value in blank.items():
                self._state.setdefault(key, value)

    @property
    def earned_seconds(self) -> int:
        self._ensure_today()
        return max(0, int(self._state["earned_seconds"]))

    @property
    def used_seconds(self) -> int:
        self._ensure_today()
        return max(0, int(self._state["used_seconds"]))

    @property
    def remaining_seconds(self) -> int:
        return max(0, self.earned_seconds - self.used_seconds)

    def available_award_minutes(self, daily_cap_minutes: int) -> int:
        available = daily_cap_minutes * 60 - self.earned_seconds
        return max(0, available // 60)

    def award_minutes(self, requested: int, daily_cap_minutes: int) -> int:
        actual = min(max(0, int(requested)), self.available_award_minutes(daily_cap_minutes))
        if actual:
            self._state["earned_seconds"] = self.earned_seconds + actual * 60
            self.flush(force=True)
        return actual

    def parent_grant_minutes(self, requested: int) -> int:
        """家长密码确认后的临时放行不受每日上限影响，但仍记录使用量。"""
        actual = max(1, int(requested))
        self._state["earned_seconds"] = self.earned_seconds + actual * 60
        self._state["parent_grants"] = int(self._state["parent_grants"]) + 1
        self.flush(force=True)
        return actual

    def consume_screen_seconds(self, seconds: int = 1) -> None:
        self._ensure_today()
        self._state["used_seconds"] = min(
            self.earned_seconds,
            self.used_seconds + max(0, int(seconds)),
        )
        self._dirty_seconds += max(0, int(seconds))
        if self._dirty_seconds >= 10:
            self.flush(force=True)

    def record_answer(self, question: dict[str, Any], selected: str) -> bool:
        self._ensure_today()
        correct_letter = str(question.get("answer", ""))
        is_correct = selected == correct_letter
        self._state["answers"] = int(self._state["answers"]) + 1
        if is_correct:
            self._state["correct"] = int(self._state["correct"]) + 1
        else:
            self._mistakes.append(
                {
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "subject": question.get("subject", ""),
                    "work": question.get("work", ""),
                    "source": question.get("source", ""),
                    "difficulty": question.get("difficulty", ""),
                    "question": question.get("question", ""),
                    "choices": question.get("choices", []),
                    "selected": selected,
                    "answer": correct_letter,
                    "explanation": question.get("explanation", ""),
                }
            )
            self._mistakes = self._mistakes[-300:]
            _write_json(MISTAKES_FILE, self._mistakes)
        self._update_question_progress(question, is_correct)
        _write_json(PROGRESS_FILE, self._progress)
        self.flush(force=True)
        return is_correct

    def _update_question_progress(
        self,
        question: dict[str, Any],
        is_correct: bool,
    ) -> dict[str, Any]:
        qid = question_id(question)
        rows = self._progress["questions"]
        current = rows.get(qid, {})
        if not isinstance(current, dict):
            current = {}
        streak = max(0, int(current.get("correct_streak", 0)))
        if is_correct:
            streak += 1
            current["total_correct"] = max(0, int(current.get("total_correct", 0))) + 1
        else:
            streak = 0
            current["total_wrong"] = max(0, int(current.get("total_wrong", 0))) + 1
        current.update(
            {
                "question": str(question.get("question", "")),
                "subject": str(question.get("subject", "")),
                "correct_streak": streak,
                "mastered": streak >= MASTERY_STREAK,
                "last_answered": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        rows[qid] = current
        return current

    def progress_for(self, question: dict[str, Any]) -> dict[str, Any]:
        value = self._progress["questions"].get(question_id(question), {})
        return dict(value) if isinstance(value, dict) else {}

    def is_mastered(self, question: dict[str, Any]) -> bool:
        return bool(self.progress_for(question).get("mastered", False))

    def eligible_questions(
        self,
        questions: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """已连续答对五次的题永久退出普通抽题池。"""
        return [question for question in questions if not self.is_mastered(question)]

    @property
    def placement_completed(self) -> bool:
        return bool(self._progress.get("placement_completed", False))

    def record_paper(
        self,
        questions: list[dict[str, Any]],
        selections: list[str],
        duration_seconds: int,
        minimum_accuracy: int,
    ) -> dict[str, Any]:
        """一次性保存完整试卷、每题选择、分科成绩和错题。"""
        self._ensure_today()
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        answer_rows: list[dict[str, Any]] = []
        subject_stats: dict[str, dict[str, int]] = {}
        correct_count = 0

        for question, selected in zip(questions, selections):
            correct_letter = str(question.get("answer", ""))
            is_correct = selected == correct_letter
            if is_correct:
                correct_count += 1

            subject = str(question.get("subject", ""))
            stats = subject_stats.setdefault(subject, {"total": 0, "correct": 0})
            stats["total"] += 1
            stats["correct"] += int(is_correct)

            row = {
                "subject": subject,
                "work": question.get("work", ""),
                "source": question.get("source", ""),
                "difficulty": question.get("difficulty", ""),
                "question": question.get("question", ""),
                "choices": question.get("choices", []),
                "selected": selected,
                "answer": correct_letter,
                "is_correct": is_correct,
                "explanation": question.get("explanation", ""),
            }
            progress = self._update_question_progress(question, is_correct)
            row["correct_streak"] = int(progress.get("correct_streak", 0))
            row["mastered"] = bool(progress.get("mastered", False))
            answer_rows.append(row)
            if not is_correct:
                self._mistakes.append({"time": timestamp[:16], **row})

        total = len(answer_rows)
        accuracy = round(correct_count * 100 / total, 1) if total else 0.0
        passed = accuracy >= max(0, int(minimum_accuracy))
        attempt = {
            "time": timestamp,
            "duration_seconds": max(0, int(duration_seconds)),
            "total": total,
            "correct": correct_count,
            "accuracy": accuracy,
            "passed": passed,
            "minimum_accuracy": int(minimum_accuracy),
            "subject_stats": subject_stats,
            "answers": answer_rows,
        }

        self._state["answers"] = int(self._state["answers"]) + total
        self._state["correct"] = int(self._state["correct"]) + correct_count
        challenge_key = "challenges_passed" if passed else "challenges_failed"
        self._state[challenge_key] = int(self._state[challenge_key]) + 1
        self._mistakes = self._mistakes[-300:]
        self._paper_attempts.append(attempt)
        self._paper_attempts = self._paper_attempts[-100:]
        if questions and all(item.get("kind") == "placement" for item in questions):
            self._progress["placement_completed"] = True

        _write_json(MISTAKES_FILE, self._mistakes)
        _write_json(PAPER_ATTEMPTS_FILE, self._paper_attempts)
        _write_json(PROGRESS_FILE, self._progress)
        self.flush(force=True)
        return attempt

    def record_challenge(self, passed: bool) -> None:
        key = "challenges_passed" if passed else "challenges_failed"
        self._state[key] = int(self._state[key]) + 1
        self.flush(force=True)

    def summary(self) -> dict[str, Any]:
        self._ensure_today()
        answers = int(self._state["answers"])
        correct = int(self._state["correct"])
        return {
            **self._state,
            "accuracy": round(correct * 100 / answers, 1) if answers else 0.0,
            "mistake_count": len(self._mistakes),
            "paper_count": len(self._paper_attempts),
            "mastered_count": sum(
                bool(item.get("mastered"))
                for item in self._progress["questions"].values()
                if isinstance(item, dict)
            ),
            "progress_count": len(self._progress["questions"]),
            "placement_completed": self.placement_completed,
        }

    @property
    def mistakes(self) -> list[dict[str, Any]]:
        return list(reversed(self._mistakes))

    @property
    def paper_attempts(self) -> list[dict[str, Any]]:
        return list(reversed(self._paper_attempts))

    def clear_mistakes(self) -> None:
        self._mistakes = []
        _write_json(MISTAKES_FILE, self._mistakes)

    def flush(self, force: bool = False) -> None:
        if force or self._dirty_seconds:
            _write_json(STATE_FILE, self._state)
            self._dirty_seconds = 0
