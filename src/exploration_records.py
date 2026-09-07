"""探索任务记录与按知识点复习；与旧试卷记录并存。"""
from copy import deepcopy
from datetime import date, datetime, timedelta
from uuid import uuid4


INTERVALS = (1, 3, 7, 14)


def schedule(progress, independent, today=None):
    today = today or date.today()
    result = dict(progress)
    previous = int(result.get("review_stage", -1))
    if independent:
        # 当天重复刷题不能推进复习间隔。
        if result.get("reviewed_on") != today.isoformat():
            previous = min(previous + 1, len(INTERVALS) - 1)
    else:
        previous = 0
    stage = max(0, previous)
    result.update(review_stage=stage, reviewed_on=today.isoformat(),
                  next_review=(today + timedelta(days=INTERVALS[stage])).isoformat(),
                  independent_successes=int(result.get("independent_successes", 0)) + int(independent),
                  supported_attempts=int(result.get("supported_attempts", 0)) + int(not independent))
    result["highest_stage"] = max(stage, int(result.get("highest_stage", 0)))
    return result


class ExplorationRecordsMixin:
    """由 LearningRecords 提供 _exploration、_save_exploration 与时间账本。"""

    def start_exploration(self, task, review_questions=None):
        row = dict(id=uuid4().hex, task_id=task["id"], title=task["title"],
                   category=task["category"], topic=task["topic"], creative=task["creative"],
                   date=date.today().isoformat(), started_at=datetime.now().isoformat(timespec="seconds"),
                   status="active", step=0, prediction="", reflection="", answers=[],
                   question_index=0, hint_used=False, first_selected="", correction_selected="",
                   scaffold=False, feedback="", rating="一般", duration_seconds=0,
                   review_questions=deepcopy(review_questions or []))
        self._exploration["attempts"].append(row)
        self._save_exploration()
        return deepcopy(row)

    @property
    def exploration_attempts(self):
        return deepcopy(list(reversed(self._exploration["attempts"])))

    def exploration_attempt(self, session_id):
        return next((deepcopy(row) for row in self._exploration["attempts"] if row["id"] == session_id), None)

    def update_exploration(self, session_id, **values):
        for row in self._exploration["attempts"]:
            if row["id"] == session_id:
                # 状态转换和审核只能经由对应方法。
                for key, value in values.items():
                    if key not in {"id", "status", "creative", "approved_at", "completed_on"}:
                        row[key] = deepcopy(value)
                self._save_exploration()
                return deepcopy(row)
        raise ValueError("任务记录不存在")

    def record_exploration_check(self, session_id, question, first, correction, hint_used, reviewed=False):
        from question_bank import question_id
        for row in self._exploration["attempts"]:
            if row["id"] != session_id or row["status"] != "active":
                continue
            if any(a["question_id"] == question_id(question) for a in row["answers"]):
                return deepcopy(row)
            independent = first == question["answer"] and not hint_used
            answer = dict(question_id=question_id(question), question=question["question"],
                          topic=question["topic"], first_selected=first, correction_selected=correction,
                          answer=question["answer"], hint_used=bool(hint_used), independent=independent,
                          corrected=bool(first != question["answer"] and correction == question["answer"]),
                          solution_reviewed=bool(reviewed), explanation=question["explanation"],
                          date=date.today().isoformat())
            row["answers"].append(answer)
            old = self._exploration["topics"].get(question["topic"], {})
            progress = schedule(old, independent)
            progress.update(last_question_id=question_id(question), last_independent=independent)
            self._exploration["topics"][question["topic"]] = progress
            self._save_exploration()
            return deepcopy(row)
        raise ValueError("任务不可作答")

    def finish_exploration(self, session_id, expected_count):
        for row in self._exploration["attempts"]:
            if row["id"] == session_id:
                if row["status"] != "active":
                    return deepcopy(row)
                if not row.get("prediction", "").strip() or not row.get("reflection", "").strip():
                    raise ValueError("请留下预测和发现")
                if len(row["answers"]) != expected_count:
                    raise ValueError("还有检验题未完成")
                row["status"] = "pending_parent" if row["creative"] else "completed"
                row["completed_on"] = date.today().isoformat()
                self._save_exploration()
                return deepcopy(row)
        raise ValueError("任务记录不存在")

    def approve_exploration(self, session_id):
        for row in self._exploration["attempts"]:
            if row["id"] == session_id and row["status"] == "pending_parent":
                row.update(status="completed", approved_at=datetime.now().isoformat(timespec="seconds"))
                self._save_exploration()
                return True
        return False

    def due_exploration_questions(self, candidates, limit=2):
        chosen = []
        topics = self._exploration["topics"]
        today = date.today().isoformat()
        for topic, progress in sorted(topics.items(), key=lambda item: item[1].get("next_review", "")):
            if progress.get("next_review", today) > today:
                continue
            matches = [q for q in candidates if q.get("topic") == topic]
            alternative = [q for q in matches if q["question_id"] != progress.get("last_question_id")]
            if matches:
                chosen.append(deepcopy((alternative or matches)[0]))
            if len(chosen) >= limit:
                break
        return chosen

    def needs_support(self, topic):
        answers = [a for row in self._exploration["attempts"] for a in row.get("answers", [])
                   if a["topic"].startswith(topic + "/")]
        return len(answers) >= 2 and all(not a["independent"] for a in answers[-2:])

    def save_observation(self, spontaneous, tried, explained, conflict, minutes, note):
        today = date.today().isoformat()
        self._exploration["observations"][today] = dict(date=today, spontaneous=bool(spontaneous),
            tried=bool(tried), explained=bool(explained), conflict=conflict,
            parent_minutes=max(0, int(minutes)), note=note.strip()[:2000])
        self._save_exploration()

    @property
    def exploration_observations(self):
        return deepcopy(self._exploration["observations"])

    @property
    def topic_progress(self):
        return deepcopy(self._exploration["topics"])
