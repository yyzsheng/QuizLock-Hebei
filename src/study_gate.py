"""Daily prerequisite practice. Local progress, separate from screen-time credit."""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import random
import unicodedata
import math

SUBJECTS = ("英语", "数学")
MIN_STUDY_SECONDS = 0
RULE_VERSION = 2
PASS_COUNT = 8


TOPICS = [
    ("comparative", "英语", "比较级", "根据 than 判断比较，把括号中的形容词改成比较级。"),
    ("past", "英语", "一般过去时", "根据 yesterday / last 等时间词，把动词改成过去式。"),
    ("present", "英语", "一般现在时", "主语是 he / she 等第三人称单数时，注意动词变化。"),
    ("preposition", "英语", "时间介词", "根据具体时间判断使用 at、on 还是 in。"),
    ("equation", "数学", "一元一次方程", "先消去常数项，再除以未知数的系数，代回检验。"),
    ("triangle", "数学", "三角形内角和", "三角形三个内角的和是 180°，用总和减去已知角。"),
    ("linear_function", "数学", "一次函数代入", "把给定的 x 值代入函数表达式，注意正负号和运算顺序。"),
    ("pythagorean", "数学", "勾股定理", "直角三角形中，两条直角边的平方和等于斜边的平方。"),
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
                       (7, 24, 25), (6, 8, 10), (9, 12, 15),
                       (10, 24, 26), (12, 16, 20), (20, 21, 29)]

# Four distinct contexts per word keep the answer unambiguous and widen the pool.
_COMPARATIVE_EXTRA = [
    ("tall", "taller", "The older tree is ___ than the younger tree.", "My brother is ___ than I am.", "That building is ___ than our school."),
    ("short", "shorter", "The blue ruler is ___ than the red one.", "This film is ___ than the first film.", "The second path is ___ than the first path."),
    ("small", "smaller", "The second box is ___ than the first box.", "This classroom is ___ than ours.", "A mouse is ___ than a rabbit."),
    ("fast", "faster", "The new train is ___ than the old train.", "A plane is ___ than a car.", "My bike is ___ than his bike."),
    ("long", "longer", "The river is ___ than the stream.", "This lesson is ___ than yesterday's lesson.", "The green rope is ___ than the blue rope."),
    ("big", "bigger", "The library is ___ than our classroom.", "This apple is ___ than that apple.", "A whale is ___ than a dolphin."),
    ("hot", "hotter", "The soup is ___ than the tea.", "July is ___ than April here.", "The water in this cup is ___ than the water in that cup."),
    ("easy", "easier", "The first problem is ___ than the last one.", "This game is ___ than that game.", "The new exercise is ___ than yesterday's exercise."),
    ("heavy", "heavier", "The suitcase is ___ than my backpack.", "This stone is ___ than that stone.", "The big box is ___ than the small box."),
    ("good", "better", "This answer is ___ than the first answer.", "Her second drawing is ___ than her first one.", "This idea is ___ than mine."),
]
COMPARATIVES += [(word, answer, sentence) for word, answer, *sentences in _COMPARATIVE_EXTRA for sentence in sentences]

_PAST_EXTRA = [
    ("go", "went", "We ___ to the library last Friday.", "He ___ home early yesterday.", "They ___ to Beijing last summer."),
    ("see", "saw", "She ___ a rainbow yesterday.", "We ___ our teacher last Monday.", "He ___ the film last night."),
    ("eat", "ate", "They ___ lunch at noon yesterday.", "I ___ noodles last night.", "She ___ an orange this morning."),
    ("buy", "bought", "He ___ a pencil yesterday.", "I ___ a new bag last week.", "They ___ some fruit last Sunday."),
    ("take", "took", "We ___ the bus yesterday.", "He ___ a picture last weekend.", "I ___ my umbrella this morning."),
    ("make", "made", "She ___ a cake yesterday.", "They ___ a paper plane last night.", "He ___ breakfast this morning."),
    ("come", "came", "My friend ___ to my house yesterday.", "They ___ here last week.", "The teacher ___ early this morning."),
    ("play", "played", "We ___ chess yesterday.", "He ___ basketball last Friday.", "She ___ the piano last night."),
    ("visit", "visited", "I ___ the museum yesterday.", "They ___ a farm last weekend.", "He ___ his aunt last month."),
    ("study", "studied", "We ___ math last night.", "He ___ for the test yesterday.", "I ___ history last Sunday."),
]
PAST += [(word, answer, sentence) for word, answer, *sentences in _PAST_EXTRA for sentence in sentences]

_PRESENT_EXTRA = [
    ("play", "plays", "She ___ tennis on Sundays.", "My brother ___ chess every evening.", "Lily ___ the guitar after school."),
    ("read", "reads", "He ___ the newspaper every morning.", "My sister ___ stories at night.", "Tom ___ for an hour every day."),
    ("like", "likes", "She ___ apples.", "My brother ___ science.", "The little girl ___ this song."),
    ("work", "works", "She ___ in a hospital.", "My uncle ___ every Saturday.", "His mother ___ at a school."),
    ("go", "goes", "He ___ to the library every week.", "My sister ___ home by bus.", "She ___ to bed at nine."),
    ("watch", "watches", "She ___ TV after dinner.", "My father ___ the news every morning.", "He ___ birds in the park on Sundays."),
    ("study", "studies", "She ___ English every morning.", "My brother ___ hard at school.", "He ___ science on Mondays."),
    ("have", "has", "My friend ___ a blue bike.", "She ___ breakfast at seven.", "He ___ two notebooks."),
    ("do", "does", "She ___ her homework in the evening.", "My father ___ the cooking on Sundays.", "He ___ his exercises every day."),
    ("teach", "teaches", "He ___ math at our school.", "My aunt ___ English.", "She ___ music every Friday."),
]
PRESENT += [(word, answer, sentence) for word, answer, *sentences in _PRESENT_EXTRA for sentence in sentences]

PREPOSITIONS += [
    ("at", "The train leaves ___ 7:30."), ("at", "We meet ___ noon."),
    ("at", "The film begins ___ 6:00."), ("at", "She wakes up ___ dawn."),
    ("at", "The shop closes ___ midnight."), ("at", "School starts ___ 8:20."),
    ("at", "I usually sleep ___ night."), ("at", "The bell rings ___ ten o'clock."),
    ("at", "We have lunch ___ twelve."), ("at", "He arrives ___ 9:15."),
    ("on", "The test is ___ Monday."), ("on", "Her birthday is ___ June 5th."),
    ("on", "We have art class ___ Friday."), ("on", "The concert is ___ Sunday evening."),
    ("on", "They visit us ___ New Year's Day."), ("on", "The meeting is ___ Tuesday morning."),
    ("on", "Our trip begins ___ April 3rd."), ("on", "He plays football ___ Saturdays."),
    ("on", "The party is ___ Christmas Day."), ("on", "We have a quiz ___ Wednesday."),
    ("on", "School opens ___ September 1st."),
    ("in", "It often rains ___ summer."), ("in", "School begins ___ September."),
    ("in", "She was born ___ 2012."), ("in", "We exercise ___ the morning."),
    ("in", "The flowers bloom ___ spring."), ("in", "It gets dark early ___ winter."),
    ("in", "He reads ___ the afternoon."), ("in", "They moved here ___ 2020."),
    ("in", "Our holiday starts ___ July."), ("in", "We often walk ___ the evening."),
    ("in", "The leaves turn yellow ___ autumn."),
]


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
                uid = f"{topic}:{sentence}"
                prompt = f"用括号中单词的正确形式填空，只填写空缺的单词。\n{sentence} ({word})"
                hint = info[3] + {"comparative": "注意 -er、双写、y 变 i 及不规则变化。",
                                  "past": "规则动词常加 -ed；不规则动词需要单独记忆。",
                                  "present": "注意 -s、-es、辅音字母加 y 变 -ies，以及 have → has。"}[topic]
                explanation = f"{sentence.replace('___', answer)}\n{word} → {answer}。{info[3]}"
        elif topic == "equation":
            a, x, b = random.randint(2, 9), random.randint(-12, 18), random.randint(-25, 25)
            c = a * x + b
            uid = f"eq:{a}:{b}:{c}"
            expression = f"{a}x" + (f" + {b}" if b > 0 else f" − {abs(b)}" if b < 0 else "")
            prompt, answer = f"解方程：{expression} = {c}。\n只填写 x 的数值。", str(x)
            hint = "等式两边先同时减去常数项，再同时除以 x 前面的系数。"
            explanation = f"{a}x = {c} − ({b}) = {c-b}，所以 x = {c-b} ÷ {a} = {x}。\n代回：{a} × ({x}) + ({b}) = {c}。"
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

    def _new_question(self, topic, used):
        for _ in range(200):
            q = make_question(topic)
            if q["id"] not in used:
                return q
        raise RuntimeError(f"题库不足，无法为 {topic} 生成新题")

    def _day(self):
        key = self.today().isoformat()
        row = self.data["days"].get(key)
        if isinstance(row, dict) and row.get("rule_version") == RULE_VERSION and isinstance(row.get("slots"), list) and len(row["slots"]) == 16:
            return row
        if isinstance(row, dict) and (row.get("parent_approved") or row.get("completed_at")):
            return row  # An already completed legacy day remains valid.
        archived = row if isinstance(row, dict) else None
        recent = set()
        for offset in range(1, 8):
            previous = self.data["days"].get((self.today() - timedelta(days=offset)).isoformat(), {})
            for slot in previous.get("slots", []) if isinstance(previous, dict) else []:
                recent.add(slot["question"]["id"])
        slots = []
        for topic, subject, *_ in TOPICS:
            for _ in range(2):
                used = recent | {s["question"]["id"] for s in slots}
                try:
                    q = self._new_question(topic, used)
                except RuntimeError:
                    q = self._new_question(topic, {s["question"]["id"] for s in slots})
                slots.append(dict(topic=topic, subject=subject, question=q,
                                  submitted=False, scored=False))
        row = dict(date=key, rule_version=RULE_VERSION, required_count=16,
                   slots=slots, current=None, active_slot=None, feedback="",
                   awaiting_next=False, hint_used=False, retry_cursor=0, events=[],
                   parent_approved=False, completed_at="", study_seconds={s: 0.0 for s in SUBJECTS})
        if archived:
            row["previous_rule"] = archived
        self.data["days"][key] = row
        self._save()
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
        return bool(row.get("parent_approved") or row.get("completed_at"))

    def subject_progress(self, subject):
        row = self._day()
        slots = [s for s in row.get("slots", []) if s["subject"] == subject]
        return sum(s["submitted"] for s in slots), len(slots), row.get("study_seconds", {}).get(subject, 0.0)

    def subject_satisfied(self, subject):
        submitted, total, _ = self.subject_progress(subject)
        return submitted == total

    def accrue(self, subject, seconds):
        """Called only for a short, verified foreground interval; never wall-clock gaps."""
        row = self._day()
        q = row.get("current")
        if (self.satisfied or not q or q["subject"] != subject or
                not math.isfinite(seconds) or not 0 < seconds <= 2.5):
            return
        before = row["study_seconds"].get(subject, 0.0)
        row["study_seconds"][subject] = before + seconds
        if int(before // 5) != int(row["study_seconds"][subject] // 5):
            self._save()

    def flush(self):
        self._save()

    def start(self, subject: str):
        row = self._day()
        if self.satisfied or subject not in SUBJECTS or row.get("awaiting_next"):
            return
        if not row.get("current"):
            initial = next((i for i, s in enumerate(row["slots"]) if s["subject"] == subject and not s["submitted"]), None)
            if initial is None and all(s["submitted"] for s in row["slots"]):
                cursor = row.get("retry_cursor", 0)
                initial = next((i for i in list(range(cursor, 16)) + list(range(cursor))
                                if row["slots"][i]["subject"] == subject and not row["slots"][i]["scored"]), None)
            if initial is None:
                return
            slot = row["slots"][initial]
            if slot["submitted"]:
                used = {s["question"]["id"] for s in row["slots"]}
                used.update(e["question_id"] for e in row["events"])
                try:
                    slot["question"] = self._new_question(slot["topic"], used)
                except RuntimeError:
                    slot["question"] = self._new_question(slot["topic"], {slot["question"]["id"]})
            row.update(active_slot=initial, current=slot["question"], hint_used=False, feedback="")
            self._save()

    def hint(self):
        row = self._day()
        if row.get("current") and not row.get("awaiting_next"):
            row.update(hint_used=True, feedback=row["current"]["hint"])
            self._save()

    def submit(self, answer: str):
        row = self._day()
        q = row.get("current")
        if not q or row.get("awaiting_next") or self.satisfied or not answer.strip():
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
            subject=q["subject"], practice_only=False))
        row["events"] = row["events"][-300:]
        slot = row["slots"][row["active_slot"]]
        slot["submitted"] = True
        slot["scored"] = independent
        if all(s["submitted"] for s in row["slots"]):
            row["retry_cursor"] = (row["active_slot"] + 1) % 16
        row.update(awaiting_next=True, feedback=("独立答对，计1分。" if independent else
                   "本题不计分。") + "\n\n" + q["explanation"])
        if all(s["submitted"] for s in row["slots"]) and sum(s["scored"] for s in row["slots"]) >= PASS_COUNT:
            row["completed_at"] = datetime.now().isoformat(timespec="seconds")
        self._save()
        return independent

    def retry(self):
        row = self._day()
        if row.get("awaiting_next"):
            row.update(current=None, active_slot=None, awaiting_next=False,
                       hint_used=False, feedback="")
            self._save()

    def approve_parent(self):
        row = self._day()
        row["parent_approved"] = True
        row["parent_approved_at"] = datetime.now().isoformat(timespec="seconds")
        self._save()

    def report(self):
        lines = ["必做练习：每日英语8题、数学8题；做完16题且独立答对至少8题，通过后可用剩余电脑时间。"]
        for key, row in sorted(self.data["days"].items(), reverse=True)[:14]:
            events = row.get("events", [])
            status = "家长今日放行" if row.get("parent_approved") else (
                "全部通过" if row.get("completed_at") else "进行中")
            if row.get("rule_version") == RULE_VERSION:
                submitted = sum(s["submitted"] for s in row["slots"])
                scored = sum(s["scored"] for s in row["slots"])
                lines.append(f"\n{key}　{status}　已做{submitted}/16题，独立答对{scored}题")
            else:
                lines.append(f"\n{key}　{status}　旧版记录：通过 {len(row.get('passed', []))}/{row.get('required_count', 10)} 项")
            for subject in SUBJECTS:
                seconds = row.get("study_seconds", {}).get(subject)
                lines.append(f"  {subject}页面用时：" + (f"{int(seconds)//60}分{int(seconds)%60}秒" if seconds is not None else "旧版未计时"))
            for topic, subject, title, _ in TOPICS:
                items = [e for e in events if e.get("topic") == topic]
                if items:
                    lines.append(f"  {subject}·{title}：作答{len(items)}次，提示{sum(bool(e.get('hint_used')) for e in items)}次，错误{sum(not e.get('correct') for e in items)}次")
        return "\n".join(lines)
