"""Shared low-level utilities, constants, and JSON helpers for the SkillForge pipeline."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


SOFT_SKILL_NAMES = frozenset(
    {
        "curiosity",
        "organization",
        "attention to detail",
        "problem solving",
        "adaptability",
        "communication",
        "leadership",
        "teamwork",
        "collaboration",
        "strategy",
        "branding",
        "management",
        "logistics",
    }
)

NUMBER_WORDS: Dict[str, int] = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}

LEVEL_RANKS: Dict[str, int] = {"entry": 0, "mid": 1, "senior": 2}

_CGPA_SCALED_RE = re.compile(
    r"(?i)\b(?:cgpa|gpa)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)\s*/\s*(10|4(?:\.0)?)"
)
_CGPA_LABELED_RE = re.compile(
    r"(?i)\b(?:cgpa|gpa)[^\d\n]{0,10}(\d{1,2}(?:\.\d{1,2})?)"
)
_CGPA_FRACTION_RE = re.compile(r"(\d\.\d+)\s*/\s*(10|4(?:\.0)?)\b")


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    return max(lower, min(upper, value))


def dedupe_preserve_order(
    values: Iterable[str],
    *,
    collapse_whitespace: bool = False,
) -> List[str]:
    seen = set()
    ordered: List[str] = []
    for value in values:
        item = " ".join(str(value or "").strip().split()) if collapse_whitespace else str(value)
        if collapse_whitespace and not item:
            continue
        if item in seen:
            continue
        seen.add(item)
        ordered.append(item)
    return ordered


def load_json_dict(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"JSON file not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a top-level JSON object in {path}")
    return data


def compile_phrase_pattern(phrase: str) -> re.Pattern[str]:
    escaped = re.escape(phrase)
    if re.fullmatch(r"[a-z0-9]+", phrase):
        return re.compile(rf"\b{escaped}\b", re.IGNORECASE)
    return re.compile(rf"(?<!\w){escaped}(?!\w)", re.IGNORECASE)


def extract_cgpa(text: str) -> Optional[Dict[str, Any]]:
    raw_text = text or ""
    match = _CGPA_SCALED_RE.search(raw_text)
    if match:
        scale_raw = match.group(2)
        return {
            "value": float(match.group(1)),
            "raw": match.group(0).strip(),
            "scale": "4" if scale_raw.startswith("4") else "10",
        }

    match = _CGPA_LABELED_RE.search(raw_text)
    if match:
        return {
            "value": float(match.group(1)),
            "raw": match.group(0).strip(),
        }

    match = _CGPA_FRACTION_RE.search(raw_text)
    if match:
        scale_raw = match.group(2)
        return {
            "value": float(match.group(1)),
            "raw": match.group(0).strip(),
            "scale": "4" if scale_raw.startswith("4") else "10",
        }

    return None
