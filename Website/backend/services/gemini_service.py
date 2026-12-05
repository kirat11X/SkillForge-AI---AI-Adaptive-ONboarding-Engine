"""Career advisor synthesis service supporting local deterministic heuristics and Gemini."""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

logger = logging.getLogger("skillforge.gemini")

DEFAULT_MODEL = "gemini-3.5-flash-lite"


class CareerAdvisorBrief(BaseModel):
    bottom_line: str
    prerequisites_acknowledged: str
    immediate_focus: List[str]
    interview_tip: str


def _clean_json_response(raw_text: str) -> Optional[Dict[str, Any]]:
    """Clean markdown json formatting or backticks and parse as dict."""
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
    if match:
        cleaned = match.group(1).strip()
    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return None


def _format_verdict(verdict: str) -> str:
    cleaned = " ".join(str(verdict or "").replace("_", " ").replace("-", " ").split()).strip()
    if not cleaned:
        return "Evaluated"
    return cleaned.title()


def _format_target_role_phrase(target_role: str) -> str:
    cleaned = " ".join(str(target_role or "").split()).strip()
    if not cleaned or cleaned.lower() in {"target role", "n/a", "unknown", "none"}:
        return "the target job description"
    return f"the target role of {cleaned}"


class CareerAdvisorService:
    """Synthesizes explainable executive career guidance from structured pipeline metrics."""

    def __init__(self, default_model: str = DEFAULT_MODEL) -> None:
        self.default_model = default_model

    @staticmethod
    def build_local_fallback(
        *,
        target_role: str,
        best_fit_role: str,
        display_score: float,
        verdict: str,
        critical_gaps: List[Dict[str, Any]],
        verified_prerequisites: List[Dict[str, Any]],
        roadmap_steps: List[Dict[str, Any]],
        infer_prerequisites: bool,
        api_key: str,
        reason: str,
        status_override: str | None = None,
    ) -> Dict[str, Any]:
        """Build deterministic local advisory brief using candidate skill and gap signals."""
        top_gaps = [g.get("name", "") for g in critical_gaps[:3] if g.get("name")]
        gaps_phrase = ", ".join(top_gaps) if top_gaps else "specialized role requirements"

        prereq_names = [p.get("skill", "") for p in verified_prerequisites[:5] if p.get("skill")]
        source_domains = list(
            dict.fromkeys(
                str(p.get("implied_by") or "").strip()
                for p in verified_prerequisites
                if str(p.get("implied_by") or "").strip()
            )
        )
        if not infer_prerequisites:
            prereq_msg = ""
        elif prereq_names:
            domains_phrase = (
                ", ".join(source_domains[:3])
                if source_domains
                else "your demonstrated advanced skills"
            )
            prereq_msg = (
                f"Foundational tools ({', '.join(prereq_names)}) have been verified as fulfilled "
                f"via your demonstrated proficiency in {domains_phrase}."
            )
        else:
            prereq_msg = (
                "No additional implied prerequisites were added beyond your explicitly listed skills."
            )

        immediate_focus: List[str] = []
        seen_focus: set[str] = set()
        for idx, step in enumerate(roadmap_steps[:5], start=1):
            if not isinstance(step, dict):
                continue
            skill_name = str(step.get("skill") or "").strip()
            if not skill_name or skill_name.lower() in seen_focus:
                continue
            seen_focus.add(skill_name.lower())
            phase_label = str(step.get("phase") or f"Phase {idx}").strip()
            immediate_focus.append(f"Execute {phase_label}: {skill_name}")
            if len(immediate_focus) >= 3:
                break
        if len(immediate_focus) < 3:
            for gap_name in top_gaps:
                if gap_name.lower() not in seen_focus:
                    seen_focus.add(gap_name.lower())
                    immediate_focus.append(f"Bridge priority requirement: {gap_name}")
                    if len(immediate_focus) >= 3:
                        break

        formatted_verdict = _format_verdict(verdict)
        target_role_phrase = _format_target_role_phrase(target_role)
        local_model = "SkillForge Heuristic Engine"

        return {
            "status": status_override or ("local_fallback" if api_key else "key_not_configured"),
            "source": "local_engine",
            "model": local_model,
            "provenance": "local_heuristic",
            "modelUsed": local_model,
            "aiGenerated": False,
            "advisoryNotice": "Generated deterministically by the local SkillForge Heuristic Engine (EU AI Act Art. 50 transparency notice).",
            "note": reason,
            "summary": {
                "bottom_line": (
                    f"You show strong alignment as a {best_fit_role} (Score: {display_score}%) "
                    f"evaluating toward {target_role_phrase}. System judgement: {formatted_verdict}. "
                    f"Key technical foundations are confirmed with targeted upskilling suggested for {gaps_phrase}."
                ),
                "prerequisites_acknowledged": prereq_msg,
                "immediate_focus": immediate_focus[:3],
                "interview_tip": (
                    f"In interviews, emphasize your proven hands-on capability in {best_fit_role} "
                    f"and articulate how your foundational expertise will allow you to ramp up quickly in {gaps_phrase}."
                ),
            },
            "verified_prerequisites": verified_prerequisites,
        }

    def generate_summary(
        self,
        target_role: str,
        best_fit_role: str,
        best_fit_score: float,
        verdict: str,
        critical_gaps: List[Dict[str, Any]],
        verified_prerequisites: List[Dict[str, Any]],
        roadmap_steps: List[Dict[str, Any]],
        candidate_skills: List[Dict[str, Any]],
        infer_prerequisites: bool = True,
        hours_per_week: Optional[int] = None,
        target_weeks: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Generate an explainable, human-readable advisory summary via local heuristics or Gemini."""
        del hours_per_week, target_weeks
        provider = os.getenv("AI_ADVISOR_PROVIDER", "local").strip().lower()
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        model_name = os.getenv("GEMINI_MODEL", self.default_model).strip() or self.default_model
        display_score = round(best_fit_score * 100, 1) if best_fit_score <= 1.0 else round(best_fit_score, 1)

        def fallback(reason: str, status_override: str | None = None) -> Dict[str, Any]:
            return self.build_local_fallback(
                target_role=target_role,
                best_fit_role=best_fit_role,
                display_score=display_score,
                verdict=verdict,
                critical_gaps=critical_gaps,
                verified_prerequisites=verified_prerequisites,
                roadmap_steps=roadmap_steps,
                infer_prerequisites=infer_prerequisites,
                api_key=api_key,
                reason=reason,
                status_override=status_override,
            )

        if provider != "gemini":
            return fallback(
                "Running in local mode (AI_ADVISOR_PROVIDER=local). Set AI_ADVISOR_PROVIDER=gemini and GEMINI_API_KEY to enable Gemini.",
                status_override="local_mode",
            )

        if not api_key:
            return fallback("GEMINI_API_KEY environment variable not set. Using local explainable engine.")

        top_strengths = [s.get("name") for s in candidate_skills[:8] if s.get("name")]
        top_gap_names = [g.get("name") for g in critical_gaps[:5] if g.get("name")]
        prereq_explanations = [
            f"{p.get('skill')} (fulfilled via {p.get('implied_by', 'advanced skills')})"
            for p in verified_prerequisites[:6]
        ]
        roadmap_milestones = [
            f"Phase {r.get('phase', 1)}: {r.get('skill', '')}"
            for r in roadmap_steps[:5]
        ]

        prompt_data = {
            "candidate_best_fit": f"{best_fit_role} ({best_fit_score}%)",
            "target_role": target_role,
            "qualification_verdict": verdict,
            "demonstrated_strengths": top_strengths,
            "verified_fulfilled_prerequisites": prereq_explanations or [
                "NumPy, Pandas, Boosting/Traditional ML algorithms are fulfilled via Machine Learning / AI experience"
            ],
            "remaining_gaps": top_gap_names,
            "roadmap_milestones": roadmap_milestones,
        }

        system_instruction = (
            "You are an encouraging, expert Career Mentor and Senior Technical Hiring Architect. "
            "A candidate's resume was just analyzed against a target Job Description. "
            "CRITICAL REQUIREMENT: Acknowledge that because the candidate knows advanced capabilities "
            "(e.g., Machine Learning / AI / Deep Learning), foundational prerequisites like NumPy, Pandas, "
            "and basic algorithms are fulfilled and do NOT need redundant beginner courses. "
            "Generate a clear, human, jargon-free summary in valid JSON format only with these exact keys:\n"
            "{\n"
            '  "bottom_line": "2-3 sentences explaining where they stand for the target role in friendly plain English",\n'
            '  "prerequisites_acknowledged": "1-2 sentences affirming that prerequisites like Pandas, NumPy, and foundational ML are confirmed as satisfied",\n'
            '  "immediate_focus": ["Action 1", "Action 2", "Action 3"],\n'
            '  "interview_tip": "1 high-value tactical tip for discussing gaps and pitching strengths in an interview"\n'
            "}"
        )

        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            logger.warning("google-genai SDK unavailable: %s", exc)
            return fallback("google-genai SDK not installed. Using local explainable engine.")

        prompt_text = f"{system_instruction}\n\nCandidate Diagnostic Data:\n{json.dumps(prompt_data, indent=2)}"

        try:
            client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    timeout=15_000,
                    retry_options=types.HttpRetryOptions(initial_delay=1.0, attempts=3),
                ),
            )
            response = client.models.generate_content(
                model=model_name,
                contents=prompt_text,
                config=types.GenerateContentConfig(
                    temperature=0.3,
                    max_output_tokens=800,
                    response_mime_type="application/json",
                    response_schema=CareerAdvisorBrief,
                ),
            )

            parsed_obj = getattr(response, "parsed", None)
            if isinstance(parsed_obj, CareerAdvisorBrief):
                brief = parsed_obj
            else:
                raw_text = getattr(response, "text", "") or ""
                parsed_dict = _clean_json_response(raw_text)
                if not parsed_dict:
                    return fallback("Could not parse valid JSON from Gemini output.")
                brief = CareerAdvisorBrief.model_validate(parsed_dict)

            focus_items = [str(item).strip() for item in brief.immediate_focus if str(item).strip()][:3]
            if not brief.bottom_line.strip():
                return fallback("Gemini output missing bottom_line.")

            return {
                "status": "success",
                "source": "gemini",
                "model": model_name,
                "provenance": "gemini",
                "modelUsed": model_name,
                "aiGenerated": True,
                "advisoryNotice": (
                    f"AI-generated career guidance by {model_name} using aggregated skill metadata only "
                    "(no raw resume text or PII; EU AI Act Art. 50)."
                ),
                "summary": {
                    "bottom_line": brief.bottom_line.strip(),
                    "prerequisites_acknowledged": brief.prerequisites_acknowledged.strip() if infer_prerequisites else "",
                    "immediate_focus": focus_items,
                    "interview_tip": brief.interview_tip.strip(),
                },
                "verified_prerequisites": verified_prerequisites,
            }
        except Exception as exc:
            logger.warning("Gemini API call failed: %s", exc)
            return fallback(f"Gemini API request failed: {exc}")


_DEFAULT_ADVISOR = CareerAdvisorService()


def generate_gemini_summary(
    target_role: str,
    best_fit_role: str,
    best_fit_score: float,
    verdict: str,
    critical_gaps: List[Dict[str, Any]],
    verified_prerequisites: List[Dict[str, Any]],
    roadmap_steps: List[Dict[str, Any]],
    candidate_skills: List[Dict[str, Any]],
    infer_prerequisites: bool = True,
    hours_per_week: Optional[int] = None,
    target_weeks: Optional[int] = None,
) -> Dict[str, Any]:
    """Generate an explainable, human-readable advisory summary."""
    return _DEFAULT_ADVISOR.generate_summary(
        target_role=target_role,
        best_fit_role=best_fit_role,
        best_fit_score=best_fit_score,
        verdict=verdict,
        critical_gaps=critical_gaps,
        verified_prerequisites=verified_prerequisites,
        roadmap_steps=roadmap_steps,
        candidate_skills=candidate_skills,
        infer_prerequisites=infer_prerequisites,
        hours_per_week=hours_per_week,
        target_weeks=target_weeks,
    )
