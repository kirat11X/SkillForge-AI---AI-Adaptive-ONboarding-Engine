from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_SRC = REPO_ROOT / "pipeline" / "skillforge Ai" / "skillforge Ai"
WEBSITE_DIR = REPO_ROOT / "Website"
for path in (PIPELINE_SRC, WEBSITE_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from backend.main import app  # noqa: E402
from module6.pckp_optimizer import optimize_roadmap_pckp  # noqa: E402


def test_pckp_respects_budget_and_precedence_invariants() -> None:
    items = [
        {"skill": "python", "value": 10.0, "estimated_hours": 10.0},
        {"skill": "numpy", "value": 12.0, "estimated_hours": 8.0},
        {"skill": "pytorch", "value": 25.0, "estimated_hours": 12.0},
        {"skill": "rust", "value": 18.0, "estimated_hours": 20.0},
    ]
    edges = [
        {"source": "python", "target": "numpy"},
        {"source": "numpy", "target": "pytorch"},
    ]
    # Budget 30h allows python (10) + numpy (8) + pytorch (12) = 30h (value=47)
    res = optimize_roadmap_pckp(items=items, edges=edges, budget_hours=30.0)
    assert res["used_hours"] <= 30.0
    selected_names = [it["skill"].lower() for it in res["selected_items"]]
    assert selected_names == ["python", "numpy", "pytorch"]
    assert res["selected_items"][0]["phase"] == "Phase 1"
    assert res["selected_items"][1]["phase"] == "Phase 2"
    assert res["selected_items"][2]["phase"] == "Phase 3"

    # Tight budget 15h cannot fit pytorch (12) + numpy (8) + python (10), so pytorch must NOT be selected
    tight = optimize_roadmap_pckp(items=items, edges=edges, budget_hours=15.0)
    assert tight["used_hours"] <= 15.0
    tight_names = {it["skill"].lower() for it in tight["selected_items"]}
    assert "pytorch" not in tight_names

    # If python & numpy are already completed, pytorch (12h) fits in 15h
    with_completed = optimize_roadmap_pckp(
        items=items,
        edges=edges,
        budget_hours=15.0,
        completed_skills=["python", "numpy"],
    )
    assert with_completed["used_hours"] <= 15.0
    assert [it["skill"].lower() for it in with_completed["selected_items"]] == ["pytorch"]


def test_pckp_100_node_dag_under_100ms() -> None:
    items = [
        {"skill": f"skill_{i}", "value": float((i % 10) + 1), "estimated_hours": float((i % 5) + 4)}
        for i in range(100)
    ]
    edges = [
        {"source": f"skill_{i // 2}", "target": f"skill_{i}"}
        for i in range(1, 100)
    ]
    res = optimize_roadmap_pckp(items=items, edges=edges, budget_hours=180.0)
    assert res["used_hours"] <= 180.0
    assert res["solver_ms"] < 100.0

    selected = {it["skill"] for it in res["selected_items"]}
    for edge in edges:
        if edge["target"] in selected:
            assert edge["source"] in selected


def test_post_reoptimize_endpoint_returns_phased_json() -> None:
    client = TestClient(app)
    resp = client.post(
        "/reoptimize",
        json={
            "roadmapItems": [
                {"skill": "Linux", "gapScore": 5.0, "jdScore": 6.0, "estimated_hours": 6.0},
                {"skill": "Docker", "gapScore": 7.0, "jdScore": 8.0, "estimated_hours": 8.0},
                {"skill": "Kubernetes", "gapScore": 9.0, "jdScore": 9.0, "estimated_hours": 14.0},
            ],
            "edges": [
                {"source": "Linux", "target": "Docker"},
                {"source": "Docker", "target": "Kubernetes"},
            ],
            "budgetHours": 16.0,
            "completedSkills": [],
            "excludedPrerequisites": [],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["usedHours"] <= 16.0
    assert data["budgetHours"] == 16.0
    assert [item["skill"] for item in data["selectedRoadmap"]] == ["Linux", "Docker"]
    assert data["selectedRoadmap"][0]["phase"] == "Phase 1"
    assert data["selectedRoadmap"][1]["phase"] == "Phase 2"
    assert len(data["deferredSkills"]) == 1
    assert data["deferredSkills"][0]["skill"] == "Kubernetes"
    assert data["solverMs"] < 100.0
