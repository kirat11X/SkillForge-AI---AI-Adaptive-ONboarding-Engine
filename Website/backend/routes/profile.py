"""No-resume onboarding profile synthesis and analysis endpoint."""

from __future__ import annotations

import json
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from ..services.pipeline_service import (
    PIPELINE_DIR,
    _get_run_pipeline_inprocess,
    build_analysis_response,
)


router = APIRouter()

DATASET_V7_PATH = (
    PIPELINE_DIR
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


class StudentProfileSynthesizer:
    """Synthesizes structured resume and role-JD text for students without a PDF resume."""

    @staticmethod
    def lookup_role(target_role: str) -> tuple[str, dict[str, Any] | None]:
        """Match free-text goal role against dataset roles by exact, alias, or substring match."""
        roles = _load_roles_dataset()
        query = " ".join(target_role.strip().lower().split())
        if not query or not roles:
            return target_role.strip(), None

        for role_name, role_data in roles.items():
            if role_name.lower() == query:
                return role_name, role_data
            for alias in role_data.get("aliases") or []:
                if str(alias).strip().lower() == query:
                    return role_name, role_data

        for role_name, role_data in roles.items():
            if query in role_name.lower() or role_name.lower() in query:
                return role_name, role_data
            for alias in role_data.get("aliases") or []:
                alias_lower = str(alias).strip().lower()
                if alias_lower and (query in alias_lower or alias_lower in query):
                    return role_name, role_data

        return target_role.strip(), None

    @staticmethod
    def synthesize_resume_text(payload: ProfileAnalyzeRequest) -> str:
        """Build synthetic resume text from student profile form fields."""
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

    def synthesize_jd_text(self, target_role: str, experience_level: str) -> str:
        """Build synthetic target-role JD text from dataset core and weighted skills."""
        matched_name, role_data = self.lookup_role(target_role)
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

    def analyze(self, payload: ProfileAnalyzeRequest) -> dict[str, Any]:
        """Run in-process pipeline analysis for a student profile request."""
        raw_target = (payload.targetRole or "").strip()
        is_discovery = raw_target.lower() in _UNDECIDED_GOALS
        mode = "resume_only" if is_discovery else "jd_comparison"

        resume_text = self.synthesize_resume_text(payload)
        jd_text = None if is_discovery else self.synthesize_jd_text(raw_target, payload.experienceLevel)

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

        matched_name, _ = self.lookup_role(raw_target) if not is_discovery else ("", None)
        return build_analysis_response(
            result,
            filename="student_profile.txt",
            mode=mode,
            infer_prerequisites=payload.inferPrerequisites,
            excluded_prerequisites=[],
            target_role_fallback=(matched_name or raw_target) if not is_discovery else None,
            candidate_level_fallback=payload.experienceLevel,
            hours_per_week=payload.hoursPerWeek,
            target_weeks=payload.targetWeeks,
        )


_DEFAULT_SYNTHESIZER = StudentProfileSynthesizer()


def _lookup_role(target_role: str) -> tuple[str, dict[str, Any] | None]:
    return _DEFAULT_SYNTHESIZER.lookup_role(target_role)


def _synthesize_resume_text(payload: ProfileAnalyzeRequest) -> str:
    return _DEFAULT_SYNTHESIZER.synthesize_resume_text(payload)


def _synthesize_jd_text(target_role: str, experience_level: str) -> str:
    return _DEFAULT_SYNTHESIZER.synthesize_jd_text(target_role, experience_level)


@router.get("/roles")
def list_roles() -> dict[str, Any]:
    """Return all supported career roles grouped by domain."""
    roles = _load_roles_dataset()
    items: list[dict[str, str]] = []
    grouped: dict[str, list[str]] = {}
    for role_name, role_data in roles.items():
        domain = str((role_data or {}).get("family") or "General").strip() or "General"
        items.append({"role": role_name, "domain": domain})
        grouped.setdefault(domain, []).append(role_name)
    items.sort(key=lambda entry: (entry["domain"], entry["role"]))
    for domain in grouped:
        grouped[domain].sort()
    return {
        "total": len(items),
        "roles": items,
        "grouped": dict(sorted(grouped.items())),
    }


@router.post("/analyze-profile")
def analyze_profile(payload: ProfileAnalyzeRequest) -> dict[str, Any]:
    """Run career analysis using onboarding profile fields instead of a PDF resume."""
    return _DEFAULT_SYNTHESIZER.analyze(payload)
