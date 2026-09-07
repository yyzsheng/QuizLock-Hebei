"""题库文件发现、校验和统一格式转换。"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Iterable

from config import APP_DATA_DIR


SUPPORTED_SUBJECTS = {"数学", "英语", "四大名著", "物理", "语文"}
SUPPORTED_DIFFICULTIES = {"easy", "moderate", "difficult"}
BUILTIN_BANK_DIR = Path(__file__).resolve().parent / "question_banks"
USER_BANK_DIR = APP_DATA_DIR / "question_banks"


def question_id(question: dict[str, Any]) -> str:
    """返回题目的稳定编号；旧题库也能据此保存掌握进度。"""
    explicit = str(question.get("id") or question.get("question_id") or "").strip()
    if explicit:
        return explicit
    identity = "\x1f".join(
        (
            str(question.get("grade_band", "")),
            str(question.get("subject", "")),
            str(question.get("source", "")),
            str(question.get("question", "")).strip(),
        )
    )
    return "q-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20]


def _runtime_builtin_dir() -> Path:
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root) / "question_banks"
    return BUILTIN_BANK_DIR


def _iter_rows(path: Path) -> Iterable[dict[str, Any]]:
    if path.suffix.lower() == ".jsonl":
        with path.open("r", encoding="utf-8-sig") as fh:
            for line_number, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError(f"第 {line_number} 行不是题目对象")
                yield value
        return

    with path.open("r", encoding="utf-8-sig") as fh:
        value = json.load(fh)
    if isinstance(value, dict):
        value = value.get("questions", [])
    if not isinstance(value, list):
        raise ValueError("JSON 顶层必须是题目列表，或包含 questions 列表")
    for row in value:
        if not isinstance(row, dict):
            raise ValueError("题目列表中存在非对象内容")
        yield row


def _normalise_choices(value: Any) -> list[str]:
    if isinstance(value, dict):
        raw = [value.get(letter, "") for letter in "ABCD"]
    elif isinstance(value, (list, tuple)):
        raw = list(value)
    else:
        raise ValueError("choices 必须是四项列表或 A-D 字典")
    if len(raw) != 4:
        raise ValueError("choices 必须正好包含四个选项")

    choices: list[str] = []
    for letter, item in zip("ABCD", raw):
        text = str(item).strip()
        if text[:2] in {"A.", "B.", "C.", "D."}:
            text = text[2:].strip()
        if not text:
            raise ValueError("选项不能为空")
        choices.append(f"{letter}. {text}")
    if len({item.split(". ", 1)[1] for item in choices}) != 4:
        raise ValueError("四个选项不能重复")
    return choices


def normalise_question(row: dict[str, Any], default_grade: str = "") -> dict[str, Any]:
    question = str(row.get("question", "")).strip()
    if not question:
        raise ValueError("题干不能为空")
    answer = str(row.get("answer", "")).strip().upper()
    if answer not in "ABCD" or len(answer) != 1:
        raise ValueError("answer 必须是 A、B、C 或 D")
    subject = str(row.get("subject", "")).strip()
    if subject not in SUPPORTED_SUBJECTS:
        raise ValueError(f"不支持的科目：{subject or '空'}")
    difficulty = str(row.get("difficulty", "moderate")).strip().lower()
    if difficulty not in SUPPORTED_DIFFICULTIES:
        raise ValueError(f"不支持的难度：{difficulty}")
    grade_band = str(row.get("grade_band", default_grade)).strip()
    if not grade_band:
        raise ValueError("缺少 grade_band 年级标识")

    item = dict(row)
    item.update(
        {
            "question": question,
            "choices": _normalise_choices(row.get("choices")),
            "answer": answer,
            "subject": subject,
            "difficulty": difficulty,
            "grade_band": grade_band,
            "explanation": str(row.get("explanation", "")).strip()
            or "本题由家长题库导入，请结合课堂笔记复习对应知识点。",
            "kind": str(row.get("kind", "practice")).strip() or "practice",
            "topic": str(row.get("topic", "")).strip() or f"{subject}·待细分",
        }
    )
    item["question_id"] = question_id(item)
    return item


def load_question_banks(
    directories: Iterable[Path] | None = None,
) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    """自动读取内置目录和家长目录中的 JSON/JSONL 题库。"""
    scan_dirs = list(directories or (_runtime_builtin_dir(), USER_BANK_DIR))
    banks: dict[str, list[dict[str, Any]]] = {}
    errors: list[str] = []
    by_grade: dict[str, dict[str, dict[str, Any]]] = {}

    for directory in scan_dirs:
        if not directory.exists():
            continue
        for path in sorted((*directory.glob("*.json"), *directory.glob("*.jsonl"))):
            try:
                for row in _iter_rows(path):
                    item = normalise_question(row)
                    # 后读取的家长文件可以更新同编号题目；不同年级互不覆盖。
                    by_grade.setdefault(item["grade_band"], {})[item["question_id"]] = item
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                errors.append(f"{path.name}: {exc}")
    banks = {grade: list(rows.values()) for grade, rows in by_grade.items()}
    return banks, errors


def merge_questions(*banks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """按稳定编号去重，靠后的题库覆盖旧内容而不改变学习记录编号。"""
    merged: dict[str, dict[str, Any]] = {}
    for bank in banks:
        for item in bank:
            merged[question_id(item)] = item
    return list(merged.values())
