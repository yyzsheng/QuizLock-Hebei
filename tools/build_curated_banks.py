"""从官方开源数据集生成 QuizLock 河北初一数学题库。

运行：python tools/build_curated_banks.py
输出文件会写入 src/question_banks/。生成过程固定排序，便于复核和更新。
"""
from __future__ import annotations

import io
import json
import re
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "src" / "question_banks"
TAL_URLS = (
    "https://raw.githubusercontent.com/math-eval/TAL-SCQ5K/main/"
    "ch_single_choice_constructed_5K/ch_single_choice_train_3K.jsonl",
    "https://raw.githubusercontent.com/math-eval/TAL-SCQ5K/main/"
    "ch_single_choice_constructed_5K/ch_single_choice_test_2K.jsonl",
)
MATHBENCH_URL = (
    "https://github.com/open-compass/MathBench/files/15384594/mathbench_v1.zip"
)
MATHBENCH_FILE = "mathbench_v1/middle_knowledge/single_choice_cn.jsonl"


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "QuizLock-bank-builder/0.3"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def plain_math(value: Any) -> str:
    """把常见 LaTeX 改成适合普通 Qt 文本控件显示的形式。"""
    text = str(value or "").strip()
    text = text.replace("【SZ】", "").replace("$$", "").replace("$", "")
    text = re.sub(r"<<<Answer\d*>>>", "（　）", text, flags=re.IGNORECASE)
    text = text.replace("\\left", "").replace("\\right", "")
    replacements = {
        r"\times": "×", r"\div": "÷", r"\cdot": "·", r"\pm": "±",
        r"\leq": "≤", r"\le": "≤", r"\geq": "≥", r"\ge": "≥",
        r"\neq": "≠", r"\ne": "≠", r"\angle": "∠", r"\triangle": "△",
        r"\parallel": "∥", r"\perp": "⊥", r"\because": "∵",
        r"\therefore": "∴", r"\pi": "π", r"\infty": "∞",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    for _ in range(5):
        changed = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", text)
        changed = re.sub(r"\\sqrt\{([^{}]+)\}", r"√(\1)", changed)
        if changed == text:
            break
        text = changed
    text = re.sub(r"\\(?:text|mathrm|mathbf)\{([^{}]*)\}", r"\1", text)
    text = text.replace("^{2}", "²").replace("^{3}", "³")
    text = text.replace("^2", "²").replace("^3", "³")
    text = text.replace("{{", "{").replace("}}", "}")
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"\\([A-Za-z]+)", r"\1", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def choices_are_valid(choices: list[str]) -> bool:
    clean = [plain_math(item) for item in choices]
    return len(clean) == 4 and all(clean) and len(set(clean)) == 4


def tal_choices(row: dict[str, Any]) -> list[str]:
    result: dict[str, str] = {}
    for group in row.get("answer_option_list", []):
        if not isinstance(group, list):
            continue
        for item in group:
            if isinstance(item, dict):
                letter = str(item.get("aoVal", "")).upper()
                if letter in "ABCD":
                    result[letter] = plain_math(item.get("content", ""))
    return [result.get(letter, "") for letter in "ABCD"]


GRADE7_INCLUDE = (
    "有理数", "数轴", "相反数", "绝对值", "整式", "代数式", "一元一次方程",
    "几何图形", "直线", "射线", "线段", "角", "相交线", "平行线", "实数",
    "平方根", "立方根", "平面直角坐标系", "坐标", "二元一次方程组",
    "不等式", "数据", "统计", "调查", "频数", "列代数式", "规律",
)
GRADE7_EXCLUDE = (
    "因式分解", "分式", "二次", "根式", "勾股", "全等", "相似", "圆",
    "函数", "反比例", "一次函数", "三角函数", "四边形", "多边形内角",
)


def tal_is_grade7(row: dict[str, Any]) -> bool:
    if not str(row.get("dataset_name", "")).startswith("mid_"):
        return False
    source_text = " ".join(str(x) for x in row.get("competition_source_list", []))
    if "初一" not in source_text and "七年级" not in source_text:
        return False
    routes = " ".join(str(x) for x in row.get("knowledge_point_routes", []))
    if "课内体系" not in routes or not any(key in routes for key in GRADE7_INCLUDE):
        return False
    if any(key in routes for key in GRADE7_EXCLUDE):
        return False
    if str(row.get("difficulty", "")) not in {"0", "1", "2"}:
        return False
    answer = str(row.get("answer_value", "")).upper()
    explanation = " ".join(str(x) for x in row.get("answer_analysis", []))
    return answer in "ABCD" and bool(explanation.strip()) and choices_are_valid(tal_choices(row))


def build_tal() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for url in TAL_URLS:
        rows.extend(json.loads(line) for line in download(url).decode("utf-8").splitlines() if line)
    candidates = sorted(
        (row for row in rows if tal_is_grade7(row)),
        key=lambda row: (int(row.get("difficulty", 9)), str(row.get("queId", ""))),
    )
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    difficulty_limits = {"0": 25, "1": 55, "2": 20}
    difficulty_used: defaultdict[str, int] = defaultdict(int)
    for row in candidates:
        level = str(row.get("difficulty", "1"))
        question = plain_math(row.get("problem", ""))
        if not question or question.casefold() in seen:
            continue
        if difficulty_used[level] >= difficulty_limits[level]:
            continue
        routes = [str(x) for x in row.get("knowledge_point_routes", []) if "知识点" in str(x)]
        topic = routes[-1].split("->")[-1] if routes else "初一课内数学"
        selected.append(
            {
                "id": f"tal-g7-{row.get('queId') or row.get('qid')}",
                "grade_band": "grade_7_hebei",
                "subject": "数学",
                "difficulty": {"0": "easy", "1": "moderate", "2": "difficult"}[level],
                "kind": "practice",
                "topic": topic,
                "source": "https://github.com/math-eval/TAL-SCQ5K",
                "license": "MIT",
                "question": question,
                "choices": tal_choices(row),
                "answer": str(row.get("answer_value", "")).upper(),
                "explanation": plain_math(" ".join(row.get("answer_analysis", []))),
            }
        )
        seen.add(question.casefold())
        difficulty_used[level] += 1
        if len(selected) == 100:
            break
    if len(selected) != 100:
        raise RuntimeError(f"TAL 初一筛选后仅得到 {len(selected)} 题，需调整筛选规则")
    return selected


MATHBENCH_TOPICS = {
    "Middle--Basic Numbers and Algebra--Real Numbers": ("有理数与实数", 18),
    "Middle--Basic Numbers and Algebra--Linear Equations in One Variable": ("一元一次方程", 9),
    "Middle--Basic Geometry--Basic Concepts of Geometry": ("几何图形基础", 14),
    "Middle--Basic Probability and Statistics--Data Collection and Organization": ("数据收集与整理", 9),
}


def mathbench_explanation(topic: str, answer: str, choices: list[str]) -> str:
    correct = choices["ABCD".index(answer)]
    guidance = {
        "有理数与实数": "先判断数的定义、符号或运算性质，再逐项排除不符合条件的选项。",
        "一元一次方程": "把含未知数的项移到一边、常数项移到另一边，合并同类项后求解。",
        "几何图形基础": "依据点、线、角等基本定义和位置关系判断，注意题目中的必要条件。",
        "数据收集与整理": "先明确总体、样本或统计图所表示的量，再按定义比较各选项。",
    }[topic]
    return f"本题考查{topic}。{guidance}正确选项为“{correct}”，所以选择{answer}。"


def build_mathbench() -> list[dict[str, Any]]:
    archive = zipfile.ZipFile(io.BytesIO(download(MATHBENCH_URL)))
    rows = [
        json.loads(line)
        for line in archive.read(MATHBENCH_FILE).decode("utf-8").splitlines()
        if line.strip()
    ]
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for source_topic, (topic, limit) in MATHBENCH_TOPICS.items():
        used = 0
        topic_rows = sorted(
            (row for row in rows if row.get("topic") == source_topic),
            key=lambda row: str(row.get("question", "")),
        )
        for row in topic_rows:
            question = plain_math(row.get("question", ""))
            question = question.replace("|a|大于零时是什么？", "当a>0时，|a|等于什么？")
            question = question.replace("|a|小于零时是什么？", "当a<0时，|a|等于什么？")
            choices = [plain_math(x) for x in row.get("options", [])]
            answer = str(row.get("answer", "")).upper()
            if (
                not question
                or question.casefold() in seen
                or answer not in "ABCD"
                or not choices_are_valid(choices)
                or any(key in question for key in ("中心对称", "旋转对称"))
            ):
                continue
            selected.append(
                {
                    "id": f"mathbench-g7-{len(selected) + 1:03d}",
                    "grade_band": "grade_7_hebei",
                    "subject": "数学",
                    "difficulty": "easy" if used < max(2, limit // 3) else "moderate",
                    "kind": "practice",
                    "topic": topic,
                    "source": "https://github.com/open-compass/MathBench",
                    "license": "Apache-2.0",
                    "question": question,
                    "choices": choices,
                    "answer": answer,
                    "explanation": mathbench_explanation(topic, answer, choices),
                }
            )
            seen.add(question.casefold())
            used += 1
            if used == limit:
                break
        if used != limit:
            raise RuntimeError(f"MathBench 的“{topic}”仅筛得 {used}/{limit} 题")
    if len(selected) != 50:
        raise RuntimeError(f"MathBench 应为 50 题，实际 {len(selected)} 题")
    return selected


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def main() -> None:
    tal = build_tal()
    mathbench = build_mathbench()
    write_jsonl(OUTPUT_DIR / "tal_scq5k_grade7_100.jsonl", tal)
    write_jsonl(OUTPUT_DIR / "mathbench_grade7_50.jsonl", mathbench)
    print(f"已生成 TAL {len(tal)} 题、MathBench {len(mathbench)} 题：{OUTPUT_DIR}")


if __name__ == "__main__":
    main()
