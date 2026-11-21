"""Daily prerequisite practice. Local progress, separate from screen-time credit."""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import random
import unicodedata
import math

SUBJECTS = ("英语", "数学")
MIN_STUDY_SECONDS = 300


TOPICS = [
    ("comparative", "英语", "比较级", "根据 than 判断比较，把括号中的形容词改成比较级。"),
    ("past", "英语", "一般过去时", "根据 yesterday / last 等时间词，把动词改成过去式。"),
    ("present", "英语", "一般现在时", "主语是 he / she 等第三人称单数时，注意动词变化。"),
    ("preposition", "英语", "时间介词", "根据具体时间判断使用 at、on 还是 in。"),
    ("equation", "数学", "一元一次方程", "先消去常数项，再除以未知数的系数，代回检验。"),
    ("triangle", "数学", "三角形内角和", "三角形三个内角的和是 180°，用总和减去已知角。"),
    ("linear_function", "数学", "一次函数代入", "把给定的 x 值代入函数表达式，注意正负号和运算顺序。"),
    ("pythagorean", "数学", "勾股定理", "直角三角形中，两条直角边的平方和等于斜边的平方。"),
    ("english_review", "英语", "英语巩固变式", "换一个句子，独立运用今天练习的方法。"),
    ("math_review", "数学", "数学巩固变式", "换一组条件，写出计算过程并检查结果。"),
]

COMPARATIVES = [
    ("tall", "taller", "Tom is ___ than Sam."),
    ("short", "shorter", "This pencil is ___ than that one."),
    ("small", "smaller", "My bag is ___ than yours."),
    ("fast", "faster", "A train is ___ than a bicycle."),
    ("long", "longer", "This road is ___ than that one."),
    ("big", "bigger", "An elephant is ___ than a cat."),
    ("hot", "hotter", "Today is ___ than yesterday."),
    ("easy", "easier", "This question is ___ than that one."),
    ("heavy", "heavier", "This box is ___ than that one."),
    ("good", "better", "This plan is ___ than the old one."),
]
PAST = [
    ("go", "went", "Lily ___ to the park yesterday."),
    ("see", "saw", "I ___ a bird yesterday."),
    ("eat", "ate", "He ___ an apple yesterday."),
    ("buy", "bought", "We ___ a book last Sunday."),
    ("take", "took", "She ___ a photo yesterday."),
    ("make", "made", "I ___ a model last night."),
    ("come", "came", "He ___ home early yesterday."),
    ("play", "played", "They ___ football yesterday."),
    ("visit", "visited", "We ___ our grandparents last Sunday."),
    ("study", "studied", "She ___ English last night."),
]
PRESENT = [
    ("play", "plays", "He ___ basketball every Saturday."),
    ("read", "reads", "She ___ a book every evening."),
    ("like", "likes", "Tom ___ building models."),
    ("work", "works", "My father ___ in a school."),
    ("go", "goes", "She ___ to school by bus every day."),
    ("watch", "watches", "He ___ the news every evening."),
    ("study", "studies", "Tom ___ English every day."),
    ("have", "has", "She ___ two brothers."),
    ("do", "does", "He ___ his homework after school every day."),
    ("teach", "teaches", "My mother ___ English."),
]
PREPOSITIONS = [
    ("at", "Our first lesson starts ___ 8:00."),
    ("on", "The class meeting is ___ Tuesday."),
    ("in", "My birthday is ___ October."),
    ("in", "The weather is usually warm ___ spring."),
    ("at", "My grandfather often reads ___ night."),
    ("on", "The school trip will be ___ May 12th."),
    ("at", "We usually have dinner ___ noon on Sunday."),
    ("in", "The students have a long holiday ___ summer."),
]
PYTHAGOREAN_TRIPLES = [(3, 4, 5), (5, 12, 13), (8, 15, 17),
                       (7, 24, 25), (6, 8, 10), (9, 12, 15)]


def make_question(topic: str, exclude: str = "") -> dict:
    """Generate a different transfer question after help, including across restart."""
    info = next(t for t in TOPICS if t[0] == topic)
    if topic in {"english_review", "math_review"}:
        candidates = (["comparative", "past", "present", "preposition"]
                      if topic == "english_review" else ["equation", "triangle"])
        for _ in range(100):
            q = make_question(random.choice(candidates))
            q.update(id=f"{topic}:{q['id']}", topic=topic, title=f"巩固变式 · {q['title']}")
            if q["id"] != exclude:
                return q
        raise RuntimeError("无法生成不同的巩固题。")
    for _ in range(100):
        if topic in {"comparative", "past", "present", "preposition"}:
            if topic == "preposition":
                answer, sentence = random.choice(PREPOSITIONS)
                uid = f"{topic}:{sentence}"
                prompt = f"在空格中填写 at、on 或 in。\n{sentence}"
                hint = info[3] + "通常 at 用于具体时刻，on 用于日期或星期，in 用于月份、季节和较长时间段。"
                explanation = f"{sentence.replace('___', answer)}\n{info[3]}"
            else:
                word, answer, sentence = random.choice({
                    "comparative": COMPARATIVES, "past": PAST, "present": PRESENT}[topic])
                uid = f"{topic}:{word}"
                prompt = f"用括号中单词的正确形式填空，只填写空缺的单词。\n{sentence} ({word})"
                hint = info[3] + {"comparative": "注意 -er、双写、y 变 i 及不规则变化。",
                                  "past": "规则动词常加 -ed；不规则动词需要单独记忆。",
                                  "present": "注意 -s、-es、辅音字母加 y 变 -ies，以及 have → has。"}[topic]
                explanation = f"{sentence.replace('___', answer)}\n{word} → {answer}。{info[3]}"
        elif topic == "equation":
            a, x, b = random.randint(2, 9), random.randint(2, 18), random.randint(1, 25)
            c = a * x + b
            uid = f"eq:{a}:{b}:{c}"
            prompt, answer = f"解方程：{a}x + {b} = {c}。\n只填写 x 的数值。", str(x)
            hint = "等式两边先同时减去常数项，再同时除以 x 前面的系数。"
            explanation = f"{a}x = {c} − {b} = {c-b}，所以 x = {c-b} ÷ {a} = {x}。\n代回：{a} × {x} + {b} = {c}。"
        elif topic == "triangle":
            a, b = random.randint(25, 75), random.randint(25, 75)
            answer = str(180 - a - b)
            uid = f"triangle:{a}:{b}"
            prompt = f"三角形的两个内角分别为 {a}° 和 {b}°。\n第三个内角是多少度？只填写数值。"
            hint = "三个内角加起来是 180°。已知两个角，先把它们相加。"
            explanation = f"第三个内角 = 180° − {a}° − {b}° = {answer}°。"
        elif topic == "linear_function":
            a = random.choice([n for n in range(-5, 6) if n != 0])
            b, x = random.randint(-12, 12), random.randint(-6, 8)
            answer = str(a * x + b)
            expression = f"{a}x" + (f" + {b}" if b > 0 else f" − {abs(b)}" if b < 0 else "")
            uid = f"linear:{a}:{b}:{x}"
            prompt = f"一次函数 y = {expression}。当 x = {x} 时，y 等于多少？只填写数值。"
            hint = "把题目给出的 x 值代入表达式，再按先乘除、后加减的顺序计算。"
            operation = f"+ {b}" if b > 0 else f"− {abs(b)}" if b < 0 else ""
            explanation = f"代入 x = {x}：y = {a} × ({x}) {operation} = {answer}。"
        else:  # pythagorean
            a, b, c = random.choice(PYTHAGOREAN_TRIPLES)
            missing = random.choice(("c", "a", "b"))
            if missing == "c":
                answer = str(c)
                prompt = f"直角三角形的两条直角边长分别是 {a} 和 {b}。斜边长是多少？只填写数值。"
                explanation = f"斜边² = {a}² + {b}² = {a*a + b*b}，所以斜边长是 {c}。"
            elif missing == "a":
                answer = str(a)
                prompt = f"直角三角形的斜边长是 {c}，一条直角边长是 {b}。另一条直角边长是多少？只填写数值。"
                explanation = f"另一条直角边² = {c}² − {b}² = {c*c - b*b}，所以边长是 {a}。"
            else:
                answer = str(b)
                prompt = f"直角三角形的斜边长是 {c}，一条直角边长是 {a}。另一条直角边长是多少？只填写数值。"
                explanation = f"另一条直角边² = {c}² − {a}² = {c*c - a*a}，所以边长是 {b}。"
            uid = f"pythagorean:{a}:{b}:{c}:{missing}"
            hint = ("两条直角边求斜边：直角边的平方和等于斜边的平方。" if missing == "c"
                    else "已知斜边和一条直角边：用斜边的平方减去已知直角边的平方。")
        if uid != exclude:
            return dict(id=uid, topic=topic, subject=info[1], title=info[2], question=prompt,
                        answer=answer, hint=hint, explanation=explanation)
    raise RuntimeError("无法生成不同的复检题，请联系家长。")


def normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).strip().casefold().split())


class StudyGate:
    def __init__(self, path: Path, today=None):
        self.path = path
        self.today = today or date.today
        try:
            self.data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}
        if not isinstance(self.data, dict) or not isinstance(self.data.get("days"), dict):
            self.data = {"version": 1, "days": {}}

    def _day(self):
        key = self.today().isoformat()
        row = self.data["days"].get(key)
        if not isinstance(row, dict) or not isinstance(row.get("passed"), list):
            row = dict(date=key, passed=[], current=None, feedback="", events=[],
                       hint_used=False, needs_retry=False, parent_approved=False, completed_at="")
            self.data["days"][key] = row
        # Older answers remain valid, but elapsed study time is never invented.
        if "study_seconds" not in row and row.get("completed_at"):
            row["previous_rule_completed_at"] = row["completed_at"]
            row["completed_at"] = ""
        row.setdefault("study_seconds", {s: 0.0 for s in SUBJECTS})
        row.setdefault("required_count", len(TOPICS))
        return row

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Keep bounded local history; never change the screen-time ledger here.
        days = self.data["days"]
        self.data["days"] = {k: days[k] for k in sorted(days)[-90:]}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    @property
    def state(self):
        return deepcopy(self._day())

    @property
    def satisfied(self):
        row = self._day()
        return bool(row.get("parent_approved")) or all(self.subject_satisfied(s) for s in SUBJECTS)

    def subject_progress(self, subject):
        row = self._day()
        topics = [t[0] for t in TOPICS if t[1] == subject]
        return sum(t in row["passed"] for t in topics), len(topics), row["study_seconds"].get(subject, 0.0)

    def subject_satisfied(self, subject):
        passed, total, seconds = self.subject_progress(subject)
        return passed == total and seconds >= MIN_STUDY_SECONDS

    def accrue(self, subject, seconds):
        """Called only for a short, verified foreground interval; never wall-clock gaps."""
        row = self._day()
        q = row.get("current")
        if (self.satisfied or not q or q["subject"] != subject or
                not math.isfinite(seconds) or not 0 < seconds <= 2.5):
            return
        before = row["study_seconds"].get(subject, 0.0)
        row["study_seconds"][subject] = min(MIN_STUDY_SECONDS, before + seconds)
        if self.subject_satisfied(subject) and q.get("practice_only"):
            row.update(current=None, feedback="", hint_used=False, needs_retry=False)
        if self.satisfied:
            row["completed_at"] = datetime.now().isoformat(timespec="seconds")
        if int(before // 5) != int(row["study_seconds"][subject] // 5):
            self._save()

    def flush(self):
        self._save()

    def start(self, subject: str):
        row = self._day()
        if self.satisfied or subject not in SUBJECTS or self.subject_satisfied(subject):
            return
        if not row.get("current"):
            remaining = [t for t in TOPICS if t[1] == subject and t[0] not in row["passed"]]
            topic = remaining[0] if remaining else random.choice([t for t in TOPICS if t[1] == subject])
            previous = next((e["question_id"] for e in reversed(row["events"]) if e["topic"] == topic[0]), "")
            question = make_question(topic[0], previous)
            question["practice_only"] = not bool(remaining)
            row.update(current=question, hint_used=False, needs_retry=False, feedback="")
            self._save()

    def hint(self):
        row = self._day()
        if row.get("current") and not row.get("needs_retry"):
            row.update(hint_used=True, feedback=row["current"]["hint"])
            self._save()

    def submit(self, answer: str):
        row = self._day()
        q = row.get("current")
        if not q or row.get("needs_retry") or self.satisfied or not answer.strip():
            return False
        correct = normalize(answer) == normalize(q["answer"])
        if q["subject"] == "数学":
            try:
                number = Decimal(normalize(answer))
                correct = number.is_finite() and number == Decimal(q["answer"])
            except InvalidOperation:
                correct = False
        independent = correct and not row.get("hint_used", False)
        row["events"].append(dict(time=datetime.now().isoformat(timespec="seconds"),
            topic=q["topic"], question_id=q["id"], question=q["question"],
            expected=q["answer"], response=answer[:100], correct=correct,
            hint_used=bool(row.get("hint_used")), independent=independent,
            subject=q["subject"], practice_only=bool(q.get("practice_only"))))
        row["events"] = row["events"][-300:]
        if independent:
            if not q.get("practice_only") and q["topic"] not in row["passed"]:
                row["passed"].append(q["topic"])
            row.update(current=None, feedback="这一项已通过。", hint_used=False, needs_retry=False)
            if self.satisfied:
                row["completed_at"] = datetime.now().isoformat(timespec="seconds")
        else:
            row.update(needs_retry=True, feedback=("看提示后答对了。接下来换一道同类题，自己试一次。" if correct
                else "这次还没做对，先看看方法，再换一道同类题。") + "\n\n" + q["explanation"])
        self._save()
        return independent

    def retry(self):
        row = self._day()
        q = row.get("current")
        if q and row.get("needs_retry"):
            replacement = make_question(q["topic"], q["id"])
            replacement["practice_only"] = bool(q.get("practice_only"))
            row.update(current=replacement, hint_used=False,
                       needs_retry=False, feedback="")
            self._save()

    def approve_parent(self):
        row = self._day()
        row["parent_approved"] = True
        row["parent_approved_at"] = datetime.now().isoformat(timespec="seconds")
        self._save()

    def report(self):
        lines = ["必做练习：每日英语5题、数学5题，每科学习页面累计至少5分钟；页面用时不代表实际思考时间。"]
        for key, row in sorted(self.data["days"].items(), reverse=True)[:14]:
            events = row.get("events", [])
            status = "家长今日放行" if row.get("parent_approved") else (
                "全部通过" if row.get("completed_at") else "进行中")
            total = row.get("required_count", len(row.get("passed", [])) if row.get("completed_at") else "旧版")
            lines.append(f"\n{key}　{status}　通过 {len(row.get('passed', []))}/{total} 项")
            for subject in SUBJECTS:
                seconds = row.get("study_seconds", {}).get(subject)
                lines.append(f"  {subject}页面用时：" + (f"{int(seconds)//60}分{int(seconds)%60}秒 / 5分钟" if seconds is not None else "旧版未计时"))
            for topic, subject, title, _ in TOPICS:
                items = [e for e in events if e.get("topic") == topic]
                if items:
                    lines.append(f"  {subject}·{title}：作答{len(items)}次，提示{sum(bool(e.get('hint_used')) for e in items)}次，错误{sum(not e.get('correct') for e in items)}次")
        return "\n".join(lines)
