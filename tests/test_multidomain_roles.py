from __future__ import annotations

import json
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
from backend.utils.parser import build_interview_prep  # noqa: E402
from module4 import gapengine  # noqa: E402
from module5 import profession_mapper  # noqa: E402
from module6 import graph_info  # noqa: E402
from module6.pckp_optimizer import optimize_roadmap_pckp  # noqa: E402
from module7.project_recommender import ProjectRecommender  # noqa: E402
from shared.resource_catalog import ResourceCatalog  # noqa: E402


DATASET_PATH = PIPELINE_SRC / "module5" / "profession_mapping_engine_dataset_v7.json"


def _load_dataset() -> dict:
    return json.loads(DATASET_PATH.read_text(encoding="utf-8"))


def _skill_entry(score: float = 8.0, confidence: float = 0.92, mentions: int = 2) -> dict:
    return {
        "resulting_score": score,
        "confidence": confidence,
        "mentions": mentions,
        "contexts": ["experience"],
        "category": "hard_skill",
        "taxonomy_category": "Domain Knowledge",
    }


def _jd_entry(weight: float = 7.5, confidence: float = 0.9, mentions: int = 2) -> dict:
    return {
        "weight": weight,
        "confidence": confidence,
        "mentions": mentions,
        "contexts": ["experience"],
        "category": "hard_skill",
        "taxonomy_category": "Domain Knowledge",
    }


def _assert_multidomain_profile(
    *,
    dataset: dict,
    resume_skills: list[str],
    jd_skills: list[str],
    expected_top3_candidates: set[str],
) -> None:
    resume_data = {sk: _skill_entry() for sk in resume_skills}
    jd_data = {sk: _jd_entry() for sk in jd_skills}

    mapping = profession_mapper.build_profession_mapping(resume_data, dataset)
    assert mapping["validation"]["is_valid"] is True
    top_roles = [r["role"] for r in mapping["top_roles"]]
    assert 1 <= len(top_roles) <= 3
    assert any(role in expected_top3_candidates for role in top_roles), (
        f"Expected one of {expected_top3_candidates} in top_roles={top_roles}"
    )

    gap_data = gapengine.GapAnalyzer().analyze(resume_data, jd_data)
    non_meta_gaps = {k: v for k, v in gap_data.items() if not str(k).startswith("__")}
    assert len(non_meta_gaps) >= len(jd_skills)
    assert any(v.get("gap_score", 0) > 0 for v in non_meta_gaps.values())

    engine = graph_info.GraphEngine(dataset=dataset, gap_data=gap_data, profession_data=mapping)
    roadmap = engine.run()
    jd_roadmap = roadmap["jd_requirement_roadmap"]
    assert len(jd_roadmap["roadmap_details"]) >= 1
    assert len(jd_roadmap["graph"]["nodes"]) >= 2

    pckp_items = [
        {
            "skill": step["skill"],
            "value": float(step.get("priority", 1.0) or 1.0),
            "estimated_hours": float(step.get("estimated_hours", 8.0) or 8.0),
        }
        for step in jd_roadmap["roadmap_details"]
    ]
    pckp_res = optimize_roadmap_pckp(
        items=pckp_items,
        edges=jd_roadmap["graph"]["edges"],
        budget_hours=40.0,
    )
    assert pckp_res["used_hours"] <= 40.0
    assert len(pckp_res["selected_items"]) >= 1


def test_multidomain_chartered_accountant() -> None:
    dataset = _load_dataset()
    _assert_multidomain_profile(
        dataset=dataset,
        resume_skills=["financial accounting", "gst compliance", "tally prime", "bank reconciliation"],
        jd_skills=["financial accounting", "financial reporting", "ifrs", "statutory audit", "sox compliance"],
        expected_top3_candidates={"Chartered Accountant", "Accountants and Auditors"},
    )


def test_multidomain_mechanical_design_engineer() -> None:
    dataset = _load_dataset()
    _assert_multidomain_profile(
        dataset=dataset,
        resume_skills=["solidworks", "thermodynamics", "gd&t"],
        jd_skills=["solidworks", "finite element analysis", "ansys", "computational fluid dynamics"],
        expected_top3_candidates={"Mechanical Engineer", "Mechanical Design Engineer"},
    )


def test_multidomain_civil_structural_engineer() -> None:
    dataset = _load_dataset()
    _assert_multidomain_profile(
        dataset=dataset,
        resume_skills=["structural analysis", "building information modeling", "autocad"],
        jd_skills=["structural analysis", "reinforced concrete design", "etabs", "revit"],
        expected_top3_candidates={"Civil Engineer", "Structural Design Engineer", "Architects"},
    )


def test_multidomain_finance_consulting_analyst() -> None:
    dataset = _load_dataset()
    _assert_multidomain_profile(
        dataset=dataset,
        resume_skills=["financial modeling", "financial accounting", "corporate strategy"],
        jd_skills=["financial modeling", "discounted cash flow", "company valuation", "mergers and acquisitions"],
        expected_top3_candidates={
            "Financial Analysts",
            "Investment Banking & Valuation Analyst",
            "Management Analysts",
        },
    )


def test_multidomain_video_editor_and_motion_designer() -> None:
    dataset = _load_dataset()
    _assert_multidomain_profile(
        dataset=dataset,
        resume_skills=["video editing", "graphic design", "2d animation"],
        jd_skills=["video editing", "color grading", "davinci resolve", "3d animation", "visual effects"],
        expected_top3_candidates={
            "Film and Video Editors",
            "Special Effects Artists and Animators",
            "Graphic Designers",
        },
    )


def test_roles_endpoint_returns_grouped_multidomain_catalog() -> None:
    client = TestClient(app)
    resp = client.get("/roles")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["total"] >= 150
    grouped = payload["grouped"]
    assert "Accountancy & Tax" in grouped
    assert "Chartered Accountant" in grouped["Accountancy & Tax"]


def test_multidomain_module7_resources_projects_and_interview_prep() -> None:
    dataset = _load_dataset()
    catalog = ResourceCatalog(
        alias_map=dataset.get("alias_map"),
        resource_fallbacks=dataset.get("resource_fallbacks"),
    )
    recommender = ProjectRecommender()

    cases = [
        (
            "Chartered Accountant",
            ["ifrs", "statutory audit", "gst compliance"],
            ["financial accounting"],
            "accountancy",
            "Accountancy & Tax",
        ),
        (
            "Mechanical Design Engineer",
            ["ansys", "finite element analysis", "thermodynamics"],
            ["solidworks"],
            "mechanical_engineering",
            "Mechanical Engineering",
        ),
        (
            "Civil Engineer",
            ["structural analysis", "etabs", "revit"],
            ["autocad"],
            "civil_engineering",
            "Civil Engineering",
        ),
        (
            "Financial Analysts",
            ["financial modeling", "discounted cash flow", "company valuation"],
            ["financial accounting"],
            "finance",
            "Commerce & Finance",
        ),
        (
            "Film and Video Editors",
            ["video editing", "color grading", "davinci resolve"],
            ["graphic design"],
            "arts_design_media",
            "Arts, Design & Media",
        ),
    ]

    for role, gap_skills, known_skills, expected_bucket, _ in cases:
        # 1. ResourceCatalog routes to non-tech domain fallback bucket with real URLs
        bucket, res_list = catalog.fallback_resources_with_bucket(gap_skills[0])
        assert bucket == expected_bucket, f"{role}: expected bucket {expected_bucket}, got {bucket}"
        assert len(res_list) >= 2
        assert all(str(r.get("url", "")).startswith("https://") for r in res_list)

        # 2. ProjectRecommender returns domain-matched projects (never unrelated software)
        projects = recommender.recommend(
            gap_skills=gap_skills,
            known_skills=known_skills,
            target_role=role,
            candidate_level="intermediate",
            limit=3,
        )
        assert len(projects) >= 1
        assert any(set(p["matchedGapSkills"]) & set(gap_skills) for p in projects)

        # 3. InterviewPrepGenerator returns curated non-generic questions
        prep = build_interview_prep(
            [{"name": sk, "gapScore": 5.0, "level": "Critical Gap"} for sk in gap_skills],
            target_role=role,
        )
        questions = prep["practiceQuestions"]
        assert len(questions) >= 3
        assert any(q["skill"].lower() in set(gap_skills) for q in questions)
        assert not any("core architecture and common failure modes" in q["question"] for q in questions)
