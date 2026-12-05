"""Interactive study-budget roadmap re-optimization endpoint backed by PCKP MILP."""

from __future__ import annotations

import sys
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..services.pipeline_service import PIPELINE_DIR

PIPELINE_SRC = PIPELINE_DIR / "skillforge Ai" / "skillforge Ai"
if str(PIPELINE_SRC) not in sys.path:
    sys.path.insert(0, str(PIPELINE_SRC))

from module6.pckp_optimizer import PCKPOptimizer  # noqa: E402

router = APIRouter()


class ReoptimizeRequest(BaseModel):
    roadmapItems: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)
    budgetHours: float = Field(default=40.0, ge=0.0)
    completedSkills: list[str] = Field(default_factory=list)
    excludedPrerequisites: list[str] = Field(default_factory=list)


class RoadmapReoptimizerService:
    """Applies precedence-constrained study-budget optimization to roadmap graphs."""

    def __init__(self, optimizer: PCKPOptimizer | None = None) -> None:
        self.optimizer = optimizer or PCKPOptimizer()

    def reoptimize(self, payload: ReoptimizeRequest) -> dict[str, Any]:
        """Compute optimal phased roadmap slice fitting within ``payload.budgetHours``."""
        result = self.optimizer.optimize(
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


_DEFAULT_REOPTIMIZER = RoadmapReoptimizerService()


@router.post("/reoptimize")
def reoptimize_roadmap(payload: ReoptimizeRequest) -> dict[str, Any]:
    """Re-solve phased learning roadmap under updated study budget and known skills."""
    return _DEFAULT_REOPTIMIZER.reoptimize(payload)
