from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

PIPELINE_SRC = Path(__file__).resolve().parents[3] / "pipeline" / "skillforge Ai" / "skillforge Ai"
if str(PIPELINE_SRC) not in sys.path:
    sys.path.insert(0, str(PIPELINE_SRC))

from module6.pckp_optimizer import optimize_roadmap_pckp  # noqa: E402

router = APIRouter()


class ReoptimizeRequest(BaseModel):
    roadmapItems: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)
    budgetHours: float = Field(default=40.0, ge=0.0)
    completedSkills: list[str] = Field(default_factory=list)
    excludedPrerequisites: list[str] = Field(default_factory=list)


@router.post("/reoptimize")
def reoptimize_roadmap(payload: ReoptimizeRequest) -> dict[str, Any]:
    result = optimize_roadmap_pckp(
        items=payload.roadmapItems,
        edges=payload.edges,
        budget_hours=payload.budgetHours,
        excluded_skills=payload.excludedPrerequisites,
        completed_skills=payload.completedSkills,
    )
    selected_roadmap = [
        {
            "skill": item.get("skill", "Unknown"),
            "phase": item.get("phase", "Phase 1"),
            "estimatedHours": item.get("estimated_hours", 8.0),
            "value": item.get("value", 0.0),
            "priority": item.get("priority", item.get("value", 0.0)),
            "reason": item.get("reason", ""),
            "resources": item.get("resources", []),
            "resourceDetails": item.get("resourceDetails", []),
        }
        for item in result["selected_items"]
    ]
    return {
        "status": "ok",
        "selectedRoadmap": selected_roadmap,
        "usedHours": result["used_hours"],
        "budgetHours": result["budget_hours"],
        "projectedCoverageGain": result["projected_coverage_gain"],
        "updatedReadinessEstimate": round(min(1.0, result["projected_coverage_gain"]), 4),
        "deferredSkills": result["deferred_skills"],
        "solverMs": result["solver_ms"],
    }
