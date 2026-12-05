"""Backend orchestration service bridging FastAPI uploads and profiles to the pipeline."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from ..utils.parser import build_structured_response
from ..utils.validation import UploadValidator
from .gemini_service import generate_gemini_summary


def _find_workspace_root() -> Path:
    current_file = Path(__file__).resolve()
    for candidate in current_file.parents:
        if (candidate / "Website").is_dir() and (candidate / "pipeline").is_dir():
            return candidate
    raise RuntimeError(
        "Could not locate the project root containing both 'Website' and 'pipeline' directories."
    )


WORKSPACE_ROOT = _find_workspace_root()
PIPELINE_DIR = WORKSPACE_ROOT / "pipeline"
INPROCESS_PIPELINE_PATH = PIPELINE_DIR / "skillforge Ai" / "skillforge Ai" / "inprocess_pipeline.py"


def _pick_dict(payload: dict, *keys: str) -> dict:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, dict):
            return value
    return {}


@lru_cache(maxsize=1)
def _get_inprocess_module():
    if not INPROCESS_PIPELINE_PATH.exists():
        raise RuntimeError(f"In-process pipeline module not found: {INPROCESS_PIPELINE_PATH}")

    pipeline_pkg_dir = str(INPROCESS_PIPELINE_PATH.parent)
    if pipeline_pkg_dir not in sys.path:
        sys.path.insert(0, pipeline_pkg_dir)

    spec = importlib.util.spec_from_file_location("skillforge_inprocess_pipeline", INPROCESS_PIPELINE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load in-process pipeline module spec.")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def warm_up_pipeline() -> None:
    """Warm up shared datasets, taxonomies, and semantic embeddings."""
    module = _get_inprocess_module()
    warm_up = getattr(module, "warm_up_resources", None)
    if warm_up is None:
        raise RuntimeError("warm_up_resources function not found in inprocess_pipeline.py")
    warm_up()


def _get_run_pipeline_inprocess():
    module = _get_inprocess_module()
    run_fn = getattr(module, "run_pipeline_inprocess", None)
    if run_fn is None:
        raise RuntimeError("run_pipeline_inprocess function not found in inprocess_pipeline.py")
    return run_fn


class SkillForgeAnalysisService:
    """Shared coordinator for running pipeline analysis and shaping API responses."""

    def build_analysis_response(
        self,
        result: dict[str, Any],
        *,
        filename: str,
        mode: str,
        infer_prerequisites: bool = True,
        excluded_prerequisites: list[str] | None = None,
        target_role_fallback: str | None = None,
        candidate_level_fallback: str | None = None,
        hours_per_week: int = 10,
        target_weeks: int = 12,
    ) -> dict[str, Any]:
        """Extract module artifacts, synthesize advisory brief, and build dashboard response."""
        gap_data = _pick_dict(result, "gap_data", "gap", "module_4")
        mapping_data = _pick_dict(result, "mapping_data", "mapping", "profession_mapping", "module_5")
        roadmap_data = _pick_dict(result, "roadmap_data", "roadmap", "adaptive_path", "module_6")
        resources_data = _pick_dict(result, "resources_data", "resources", "learning_resources", "module_7")
        resume_skill_data = _pick_dict(result, "resume_combined", "resume_skill_data", "resume_skills", "module_2")
        reasoning_data = _pick_dict(result, "reasoning_data", "reasoning", "reasoning_trace", "module_8")

        if candidate_level_fallback:
            if "__meta__" not in gap_data or not isinstance(gap_data.get("__meta__"), dict):
                gap_data["__meta__"] = {}
            if not gap_data["__meta__"].get("candidate_level_profile"):
                gap_data["__meta__"]["candidate_level_profile"] = {"level": candidate_level_fallback}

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
        candidate_skills.sort(key=lambda item: item["score"], reverse=True)

        top_roles = mapping_data.get("top_roles", [])
        best_fit = top_roles[0] if top_roles else {}

        if mode == "resume_only":
            target_role = "Career Discovery (Resume-Only)"
            prof_resources = resources_data.get("profession_resources") or []
            first_prof_items = (
                prof_resources[0].get("items", [])
                if prof_resources and isinstance(prof_resources[0], dict)
                else []
            )
            roadmap_steps = first_prof_items or roadmap_data.get("roadmap_details", [])
        else:
            target_role = roadmap_data.get("target_jd_role") or target_role_fallback or "Target Role"
            if not roadmap_data.get("target_jd_role"):
                roadmap_data["target_jd_role"] = target_role
            roadmap_steps = (
                resources_data.get("jd_requirement_resources", {}).get("items", [])
                or roadmap_data.get("roadmap_details", [])
            )

        verdict = (
            reasoning_data.get("jd_qualification_assessment", {}).get("verdict")
            or ("Career Discovery" if mode == "resume_only" else "Evaluated")
        )

        gemini_summary = generate_gemini_summary(
            target_role=target_role,
            best_fit_role=best_fit.get("role", "Candidate Profile"),
            best_fit_score=best_fit.get("score", 0.0),
            verdict=verdict,
            critical_gaps=critical_gaps,
            verified_prerequisites=roadmap_data.get("verified_prerequisites", []),
            roadmap_steps=roadmap_steps,
            candidate_skills=candidate_skills,
            infer_prerequisites=infer_prerequisites,
            hours_per_week=hours_per_week,
            target_weeks=target_weeks,
        )

        return build_structured_response(
            filename=filename,
            gap_data=gap_data,
            mapping_data=mapping_data,
            roadmap_data=roadmap_data,
            resources_data=resources_data,
            resume_skill_data=resume_skill_data,
            gemini_summary=gemini_summary,
            reasoning_data=reasoning_data,
            mode=mode,
            infer_prerequisites=infer_prerequisites,
            excluded_prerequisites=excluded_prerequisites or [],
            hours_per_week=hours_per_week,
            target_weeks=target_weeks,
        )

    def analyze_resume(
        self,
        *,
        filename: str,
        file_bytes: bytes,
        jd_filename: str | None = None,
        jd_file_bytes: bytes | None = None,
        jd_text: str | None = None,
        infer_prerequisites: bool = True,
        excluded_prerequisites: list[str] | None = None,
    ) -> dict[str, Any]:
        """Write uploaded documents to a scoped temp directory and run the pipeline."""
        clean_jd_text = jd_text.strip() if jd_text and jd_text.strip() else None
        mode = "jd_comparison" if (jd_file_bytes is not None or clean_jd_text is not None) else "resume_only"

        safe_filename = UploadValidator.sanitize_filename(filename)
        temp_dir = tempfile.TemporaryDirectory(prefix="skillforge_req_")
        try:
            temp_root = Path(temp_dir.name)
            upload_path = temp_root / f"resume_{safe_filename}"
            upload_path.write_bytes(file_bytes)

            jd_upload_path: Path | None = None
            if jd_file_bytes is not None and jd_filename:
                safe_jd_filename = UploadValidator.sanitize_filename(jd_filename)
                jd_upload_path = temp_root / f"jd_{safe_jd_filename}"
                jd_upload_path.write_bytes(jd_file_bytes)

            try:
                run_pipeline_inprocess = _get_run_pipeline_inprocess()
                result = run_pipeline_inprocess(
                    resume_path=str(upload_path),
                    jd_path=str(jd_upload_path) if jd_upload_path is not None else None,
                    jd_text=clean_jd_text,
                    infer_prerequisites=infer_prerequisites,
                    excluded_prerequisites=excluded_prerequisites,
                )
            except Exception as exc:  # pragma: no cover - surfaced through API
                raise RuntimeError(f"Pipeline execution failed: {exc}") from exc
        finally:
            temp_dir.cleanup()

        if not isinstance(result, dict):
            raise RuntimeError("In-process pipeline returned an unexpected response type.")

        return self.build_analysis_response(
            result,
            filename=safe_filename,
            mode=mode,
            infer_prerequisites=infer_prerequisites,
            excluded_prerequisites=excluded_prerequisites,
        )


_DEFAULT_SERVICE = SkillForgeAnalysisService()


def build_analysis_response(
    result: dict[str, Any],
    *,
    filename: str,
    mode: str,
    infer_prerequisites: bool = True,
    excluded_prerequisites: list[str] | None = None,
    target_role_fallback: str | None = None,
    candidate_level_fallback: str | None = None,
    hours_per_week: int = 10,
    target_weeks: int = 12,
) -> dict[str, Any]:
    """Assemble standardized API analysis payload from pipeline results."""
    return _DEFAULT_SERVICE.build_analysis_response(
        result,
        filename=filename,
        mode=mode,
        infer_prerequisites=infer_prerequisites,
        excluded_prerequisites=excluded_prerequisites,
        target_role_fallback=target_role_fallback,
        candidate_level_fallback=candidate_level_fallback,
        hours_per_week=hours_per_week,
        target_weeks=target_weeks,
    )


def analyze_resume(
    filename: str,
    file_bytes: bytes,
    jd_filename: str | None = None,
    jd_file_bytes: bytes | None = None,
    jd_text: str | None = None,
    infer_prerequisites: bool = True,
    excluded_prerequisites: list[str] | None = None,
) -> dict:
    """Run full resume/JD analysis and format response for the frontend."""
    return _DEFAULT_SERVICE.analyze_resume(
        filename=filename,
        file_bytes=file_bytes,
        jd_filename=jd_filename,
        jd_file_bytes=jd_file_bytes,
        jd_text=jd_text,
        infer_prerequisites=infer_prerequisites,
        excluded_prerequisites=excluded_prerequisites,
    )
