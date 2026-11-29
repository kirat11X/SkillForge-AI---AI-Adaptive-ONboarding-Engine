from __future__ import annotations

import json
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from ..services.gemini_service import generate_gemini_summary
from ..services.pipeline_service import (
    WORKSPACE_ROOT,
    _get_run_pipeline_inprocess,
    _pick_dict,
)
from ..utils.parser import build_structured_response


router = APIRouter()

DATASET_V7_PATH = (
    WORKSPACE_ROOT
    / "pipeline"
    / "skillforge Ai"
    / "skillforge Ai"
    / "module5"
    / "profession_mapping_engine_dataset_v7.json"
)

_UNDECIDED_GOALS = {"", "not sure", "none", "undecided", "n/a", "explore", "exploring"}


class ProfileAnalyzeRequest(BaseModel):
    name: str | None = None
    education: str = Field(..., min_length=1)
    interests: list[str] = Field(default_factory=list)
    currentSkills: list[str] = Field(default_factory=list)
    targetRole: str | None = None
    experienceLevel: Literal["beginner", "intermediate", "advanced"] = "beginner"
    hoursPerWeek: int = Field(default=10, ge=1, le=80)
    targetWeeks: int = Field(default=12, ge=1, le=104)
    inferPrerequisites: bool = True

    @field_validator("experienceLevel", mode="before")
    @classmethod
    def _normalize_experience_level(cls, value: Any) -> str:
        text = str(value or "beginner").strip().lower()
        if text in {"beginner", "intermediate", "advanced"}:
            return text
        if "begin" in text or "entry" in text or "student" in text:
            return "beginner"
        if "adv" in text or "senior" in text:
            return "advanced"
        return "intermediate"


@lru_cache(maxsize=1)
def _load_roles_dataset() -> dict[str, dict[str, Any]]:
    if not DATASET_V7_PATH.is_file():
        return {}
    payload = json.loads(DATASET_V7_PATH.read_text(encoding="utf-8"))
    roles = payload.get("roles", {})
    return roles if isinstance(roles, dict) else {}


def _lookup_role(target_role: str) -> tuple[str, dict[str, Any] | None]:
    roles = _load_roles_dataset()
    query = " ".join(target_role.strip().lower().split())
    if not query or not roles:
        return target_role.strip(), None

    # 1. Exact match on role name or alias
    for role_name, role_data in roles.items():
        if role_name.lower() == query:
            return role_name, role_data
        for alias in role_data.get("aliases") or []:
            if str(alias).strip().lower() == query:
                return role_name, role_data

    # 2. Substring match on role name or alias
    for role_name, role_data in roles.items():
        if query in role_name.lower() or role_name.lower() in query:
            return role_name, role_data
        for alias in role_data.get("aliases") or []:
            alias_lower = str(alias).strip().lower()
            if alias_lower and (query in alias_lower or alias_lower in query):
                return role_name, role_data

    return target_role.strip(), None


def _synthesize_resume_text(payload: ProfileAnalyzeRequest) -> str:
    candidate_name = (payload.name or "Student Candidate").strip()
    skills_clean = [s.strip() for s in payload.currentSkills if s and s.strip()]
    interests_clean = [i.strip() for i in payload.interests if i and i.strip()]

    level_desc = {
        "beginner": "Currently building foundational skills through coursework and starter projects.",
        "intermediate": "Applied core concepts in academic or personal projects and ready for production depth.",
        "advanced": "Experienced in designing and shipping complex technical systems.",
    }.get(payload.experienceLevel, "")

    lines = [
        candidate_name,
        f"Experience Level: {payload.experienceLevel}",
        "",
        "Education",
        payload.education.strip(),
        "",
        "Skills",
        ", ".join(skills_clean) if skills_clean else "Problem Solving",
        "",
        "Projects",
    ]
    if interests_clean:
        lines.append(f"Interested in {', '.join(interests_clean)}. {level_desc}".strip())
    else:
        lines.append(level_desc)

    return "\n".join(lines).strip() + "\n"


def _synthesize_jd_text(target_role: str, experience_level: str) -> str:
    matched_name, role_data = _lookup_role(target_role)
    if not role_data:
        return (
            f"Role: {matched_name}\n"
            f"Experience Level: {experience_level}\n\n"
            "Required Skills\n"
            f"- {matched_name}\n"
        )

    core_skills = [str(s).strip() for s in (role_data.get("core_skills") or []) if str(s).strip()]
    weights = role_data.get("weights") or {}
    weighted_sorted = [
        str(k).strip()
        for k, _ in sorted(weights.items(), key=lambda kv: float(kv[1]), reverse=True)
        if str(k).strip()
    ]

    required: list[str] = []
    seen: set[str] = set()
    for sk in core_skills + weighted_sorted:
        sk_lower = sk.lower()
        if sk_lower not in seen:
            seen.add(sk_lower)
            required.append(sk)
        if len(required) >= 10:
            break

    description = str(role_data.get("description") or f"Target role: {matched_name}.").strip()
    req_bullets = "\n".join(f"- {sk}" for sk in required)
    return (
        f"Role: {matched_name}\n"
        f"Experience Level: {experience_level}\n\n"
        "About the Role\n"
        f"{description}\n\n"
        "Required Skills\n"
        f"{req_bullets}\n"
    )


@router.post("/analyze-profile")
def analyze_profile(payload: ProfileAnalyzeRequest) -> dict[str, Any]:
    raw_target = (payload.targetRole or "").strip()
    is_discovery = raw_target.lower() in _UNDECIDED_GOALS
    mode = "resume_only" if is_discovery else "jd_comparison"

    resume_text = _synthesize_resume_text(payload)
    jd_text = None if is_discovery else _synthesize_jd_text(raw_target, payload.experienceLevel)

    with tempfile.TemporaryDirectory(prefix="skillforge_profile_") as tmp_dir:
        resume_path = Path(tmp_dir) / "student_profile.txt"
        resume_path.write_text(resume_text, encoding="utf-8")

        try:
            run_pipeline_inprocess = _get_run_pipeline_inprocess()
            result = run_pipeline_inprocess(
                resume_path=str(resume_path),
                jd_text=jd_text,
                infer_prerequisites=payload.inferPrerequisites,
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Profile pipeline execution failed: {exc}") from exc

    if not isinstance(result, dict):
        raise HTTPException(status_code=500, detail="In-process pipeline returned an unexpected response type.")

    gap_data = _pick_dict(result, "gap_data", "gap", "module_4")
    mapping_data = _pick_dict(result, "mapping_data", "mapping", "profession_mapping", "module_5")
    roadmap_data = _pick_dict(result, "roadmap_data", "roadmap", "adaptive_path", "module_6")
    resources_data = _pick_dict(result, "resources_data", "resources", "learning_resources", "module_7")
    resume_skill_data = _pick_dict(result, "resume_skill_data", "resume_skills", "module_2")
    reasoning_data = _pick_dict(result, "reasoning_data", "reasoning", "reasoning_trace", "module_8")

    # Preserve explicit profile experienceLevel when pipeline metadata is missing
    if "__meta__" not in gap_data or not isinstance(gap_data.get("__meta__"), dict):
        gap_data["__meta__"] = {}
    if not gap_data["__meta__"].get("candidate_level_profile"):
        gap_data["__meta__"]["candidate_level_profile"] = {"level": payload.experienceLevel}

    critical_gaps = [
        {"name": skill, "gapScore": details.get("gap_score", 0)}
        for skill, details in gap_data.items()
        if not str(skill).startswith("__") and isinstance(details, dict) and details.get("action") == "top priority"
    ]
    candidate_skills = [
        {"name": skill, "score": details.get("resulting_score", 0)}
        for skill, details in resume_skill_data.items()
        if not str(skill).startswith("__") and isinstance(details, dict)
    ]
    candidate_skills.sort(key=lambda x: x["score"], reverse=True)

    top_roles = mapping_data.get("top_roles", [])
    best_fit = top_roles[0] if top_roles else {}

    if mode == "resume_only":
        target_role_label = "Career Discovery (Resume-Only)"
        prof_resources = resources_data.get("profession_resources") or []
        first_prof_items = (
            prof_resources[0].get("items", [])
            if prof_resources and isinstance(prof_resources[0], dict)
            else []
        )
        roadmap_steps = first_prof_items or roadmap_data.get("roadmap_details", [])
    else:
        matched_name, _ = _lookup_role(raw_target)
        target_role_label = roadmap_data.get("target_jd_role") or matched_name or raw_target
        if not roadmap_data.get("target_jd_role"):
            roadmap_data["target_jd_role"] = target_role_label
        roadmap_steps = (
            resources_data.get("jd_requirement_resources", {}).get("items", [])
            or roadmap_data.get("roadmap_details", [])
        )

    verdict = (
        reasoning_data.get("jd_qualification_assessment", {}).get("verdict")
        or ("Career Discovery" if mode == "resume_only" else "Evaluated")
    )

    gemini_summary = generate_gemini_summary(
        target_role=target_role_label,
        best_fit_role=best_fit.get("role", "Candidate Profile"),
        best_fit_score=best_fit.get("score", 0.0),
        verdict=verdict,
        critical_gaps=critical_gaps,
        verified_prerequisites=roadmap_data.get("verified_prerequisites", []),
        roadmap_steps=roadmap_steps,
        candidate_skills=candidate_skills,
        infer_prerequisites=payload.inferPrerequisites,
        hours_per_week=payload.hoursPerWeek,
        target_weeks=payload.targetWeeks,
    )

    return build_structured_response(
        filename="student_profile.txt",
        gap_data=gap_data,
        mapping_data=mapping_data,
        roadmap_data=roadmap_data,
        resources_data=resources_data,
        resume_skill_data=resume_skill_data,
        gemini_summary=gemini_summary,
        reasoning_data=reasoning_data,
        mode=mode,
        infer_prerequisites=payload.inferPrerequisites,
        excluded_prerequisites=[],
        hours_per_week=payload.hoursPerWeek,
        target_weeks=payload.targetWeeks,
    )
