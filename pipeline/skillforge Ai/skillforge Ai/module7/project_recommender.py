from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable


PROJECTS_JSON_PATH = Path(__file__).resolve().parent / "projects.json"

_DIFFICULTY_RANK = {
    "beginner": 0,
    "intermediate": 1,
    "advanced": 2,
}

_LEVEL_AFFINITY = {
    "beginner": {"beginner": 3.0, "intermediate": 1.5, "advanced": -1.5},
    "intermediate": {"beginner": 1.0, "intermediate": 3.0, "advanced": 1.5},
    "advanced": {"beginner": -0.5, "intermediate": 2.0, "advanced": 3.0},
}


@lru_cache(maxsize=1)
def load_projects() -> list[dict[str, Any]]:
    """Load curated portfolio projects from projects.json."""
    if not PROJECTS_JSON_PATH.is_file():
        return []
    payload = json.loads(PROJECTS_JSON_PATH.read_text(encoding="utf-8"))
    projects = payload.get("projects", [])
    return [p for p in projects if isinstance(p, dict)]


def _normalize_skill_list(skills: Iterable[Any] | None) -> list[str]:
    if not skills:
        return []
    normalized: list[str] = []
    seen: set[str] = set()
    for item in skills:
        if isinstance(item, dict):
            raw = item.get("name") or item.get("skill") or ""
        else:
            raw = str(item or "")
        clean = " ".join(raw.strip().lower().split())
        if clean and clean not in seen:
            seen.add(clean)
            normalized.append(clean)
    return normalized


def _normalize_level(candidate_level: str | None) -> str:
    raw = (candidate_level or "").strip().lower()
    if raw in _DIFFICULTY_RANK:
        return raw
    if "begin" in raw or "entry" in raw or "junior" in raw or "student" in raw:
        return "beginner"
    if "adv" in raw or "senior" in raw or "expert" in raw:
        return "advanced"
    return "intermediate"


def _role_alignment_score(project_roles: list[str], target_role: str | None) -> tuple[float, str]:
    clean_target = (target_role or "").strip()
    if not clean_target or clean_target.lower() in {"n/a", "not sure", "career discovery (resume-only)"}:
        return 0.0, (project_roles[0] if project_roles else "General Software")

    target_lower = clean_target.lower()
    target_tokens = {tok for tok in target_lower.replace("-", " ").split() if len(tok) > 1}

    best_score = 0.0
    matched_role = project_roles[0] if project_roles else clean_target
    for role in project_roles:
        role_lower = role.lower()
        if role_lower == target_lower:
            return 6.0, role
        if target_lower in role_lower or role_lower in target_lower:
            if 4.5 > best_score:
                best_score = 4.5
                matched_role = role
            continue
        role_tokens = {tok for tok in role_lower.replace("-", " ").split() if len(tok) > 1}
        overlap = target_tokens & role_tokens
        if overlap:
            token_score = 2.0 * (len(overlap) / max(len(target_tokens), 1))
            if token_score > best_score:
                best_score = token_score
                matched_role = role

    return best_score, matched_role


def recommend_projects(
    gap_skills: Iterable[Any] | None,
    known_skills: Iterable[Any] | None = None,
    target_role: str | None = None,
    candidate_level: str | None = None,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Recommend 3-4 tailored portfolio projects based on skill gaps, known skills, role, and level."""
    projects = load_projects()
    if not projects or limit <= 0:
        return []

    gap_list = _normalize_skill_list(gap_skills)
    gap_set = set(gap_list)
    known_set = set(_normalize_skill_list(known_skills))
    level_key = _normalize_level(candidate_level)
    level_weights = _LEVEL_AFFINITY[level_key]

    scored: list[tuple[float, int, str, dict[str, Any]]] = []
    for proj in projects:
        req_skills = _normalize_skill_list(proj.get("requiredSkills"))
        req_set = set(req_skills)

        # Preserve priority order of gap_list where possible
        matched_gap = [s for s in gap_list if s in req_set]
        if not matched_gap:
            matched_gap = [s for s in req_skills if s in gap_set]
        matched_known = [s for s in req_skills if s in known_set]

        role_score, display_role = _role_alignment_score(
            [str(r) for r in (proj.get("targetRoles") or []) if r],
            target_role,
        )

        difficulty = str(proj.get("difficulty", "Intermediate"))
        diff_score = level_weights.get(difficulty.lower(), 1.0)

        # Score: gap skill overlap is primary, supported by role alignment, difficulty fit, and known-skill bridge
        gap_overlap_score = len(matched_gap) * 4.0
        known_bridge_score = min(len(matched_known), 3) * 1.0
        total_score = gap_overlap_score + role_score + diff_score + known_bridge_score

        est_hours = int(proj.get("estimatedHours", 24))
        proj_id = str(proj.get("id", ""))

        formatted = {
            "id": proj_id,
            "title": str(proj.get("title", "")),
            "difficulty": difficulty if difficulty in {"Beginner", "Intermediate", "Advanced"} else "Intermediate",
            "estimatedHours": est_hours,
            "targetRole": display_role,
            "matchedGapSkills": matched_gap,
            "summary": str(proj.get("summary", "")),
            "deliverables": [str(d) for d in (proj.get("deliverables") or [])],
            "portfolioImpact": str(proj.get("portfolioImpact", "")),
        }
        scored.append((total_score, -est_hours, proj_id, formatted))

    scored.sort(key=lambda item: (-item[0], -item[1], item[2]))
    return [item[3] for item in scored[:limit]]
