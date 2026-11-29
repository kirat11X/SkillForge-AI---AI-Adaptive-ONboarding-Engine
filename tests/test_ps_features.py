from __future__ import annotations

import re
import sys
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
WEBSITE_DIR = REPO_ROOT / "Website"
PIPELINE_DIR = REPO_ROOT / "pipeline" / "skillforge Ai" / "skillforge Ai"

for path_entry in (str(WEBSITE_DIR), str(PIPELINE_DIR)):
    if path_entry not in sys.path:
        sys.path.insert(0, path_entry)

from backend.main import app  # noqa: E402
from backend.utils.parser import build_interview_prep, build_weekly_timeline  # noqa: E402
from module7.project_recommender import load_projects, recommend_projects  # noqa: E402


client = TestClient(app)


def _assert_project_shape(proj: dict) -> None:
    expected_keys = {
        "id",
        "title",
        "difficulty",
        "estimatedHours",
        "targetRole",
        "matchedGapSkills",
        "summary",
        "deliverables",
        "portfolioImpact",
    }
    assert expected_keys.issubset(proj.keys())
    assert proj["difficulty"] in {"Beginner", "Intermediate", "Advanced"}
    assert isinstance(proj["estimatedHours"], int) and proj["estimatedHours"] > 0
    assert isinstance(proj["matchedGapSkills"], list)
    assert isinstance(proj["deliverables"], list) and len(proj["deliverables"]) >= 2
    assert isinstance(proj["summary"], str) and proj["summary"]
    assert isinstance(proj["portfolioImpact"], str) and proj["portfolioImpact"]


def _assert_timeline_shape(timeline: list[dict], expected_hours_per_week: int, expected_weeks: int) -> None:
    assert len(timeline) >= 1
    total_hours = 0
    week_cursor = 1
    for block in timeline:
        assert {
            "weekRange",
            "phase",
            "focusSkills",
            "suggestedActivity",
            "milestone",
            "estimatedHours",
        }.issubset(block.keys())
        match = re.match(r"^Weeks?\s+(\d+)(?:-(\d+))?$", block["weekRange"])
        assert match is not None, f"Invalid weekRange format: {block['weekRange']}"
        start_w = int(match.group(1))
        end_w = int(match.group(2) or start_w)
        assert start_w == week_cursor, f"Non-consecutive weekRange: expected start {week_cursor}, got {start_w}"
        assert end_w >= start_w
        week_cursor = end_w + 1
        num_weeks = end_w - start_w + 1
        assert block["estimatedHours"] == num_weeks * expected_hours_per_week
        total_hours += block["estimatedHours"]
        assert isinstance(block["focusSkills"], list)
        assert block["suggestedActivity"]
        assert block["milestone"]
    assert week_cursor - 1 == expected_weeks
    assert total_hours == expected_weeks * expected_hours_per_week


def _assert_interview_prep_shape(prep: dict) -> None:
    assert {"targetRole", "focusAreas", "practiceQuestions", "preparationChecklist"}.issubset(prep.keys())
    assert isinstance(prep["targetRole"], str) and prep["targetRole"]
    assert isinstance(prep["focusAreas"], list) and len(prep["focusAreas"]) >= 1
    assert isinstance(prep["practiceQuestions"], list) and 4 <= len(prep["practiceQuestions"]) <= 6
    for q in prep["practiceQuestions"]:
        assert {"question", "skill", "difficulty", "tip"}.issubset(q.keys())
        assert q["question"] and q["skill"] and q["difficulty"] and q["tip"]
    assert isinstance(prep["preparationChecklist"], list) and len(prep["preparationChecklist"]) >= 3


def test_projects_catalog_and_recommender() -> None:
    projects = load_projects()
    assert 30 <= len(projects) <= 40

    domains = {p.get("domain") for p in projects}
    assert {
        "AI/ML",
        "Data Science",
        "Full Stack",
        "Backend",
        "Frontend",
        "DevOps/Cloud",
        "Systems",
        "Cybersecurity",
    }.issubset(domains)

    difficulties = {p.get("difficulty") for p in projects}
    assert difficulties == {"Beginner", "Intermediate", "Advanced"}

    recs = recommend_projects(
        gap_skills=["react", "node.js", "sql", "rest api"],
        known_skills=["html", "css", "javascript"],
        target_role="Full Stack Developer",
        candidate_level="beginner",
        limit=4,
    )
    assert 3 <= len(recs) <= 4
    for proj in recs:
        _assert_project_shape(proj)
    assert any(proj["matchedGapSkills"] for proj in recs)


def test_weekly_timeline_and_interview_prep_builders() -> None:
    roadmap_items = [
        {"skill": "SQL", "phase": "Phase 1: Foundations", "resources": ["SQLBolt"]},
        {"skill": "Node.js", "phase": "Phase 2: Backend", "resources": ["Node.js Docs"]},
        {"skill": "React", "phase": "Phase 3: Frontend", "resources": ["React Docs"]},
        {"skill": "Docker", "phase": "Phase 4: Deployment", "resources": ["Docker Getting Started"]},
    ]
    timeline = build_weekly_timeline(roadmap_items, hours_per_week=10, target_weeks=12)
    assert len(timeline) == 4
    _assert_timeline_shape(timeline, expected_hours_per_week=10, expected_weeks=12)

    gap_items = [
        {"name": "Node.js", "gapScore": 0.9, "level": "Critical Gap"},
        {"name": "React", "gapScore": 0.8, "level": "Critical Gap"},
        {"name": "SQL", "gapScore": 0.7, "level": "Moderate Gap"},
        {"name": "Docker", "gapScore": 0.5, "level": "Moderate Gap"},
    ]
    prep = build_interview_prep(gap_items, target_role="Full Stack Developer", best_fit_role="Frontend Developer")
    _assert_interview_prep_shape(prep)
    assert prep["targetRole"] == "Full Stack Developer"
    question_skills = {q["skill"].lower() for q in prep["practiceQuestions"]}
    assert {"node.js", "react", "sql"}.issubset(question_skills)


def test_analyze_profile_ps_example_1_career_discovery() -> None:
    payload = {
        "name": "Aarav",
        "education": "B.Tech CS 2nd Year",
        "interests": ["AI", "Problem Solving"],
        "currentSkills": ["Python", "Basic Mathematics"],
        "targetRole": "Not sure",
        "experienceLevel": "beginner",
        "hoursPerWeek": 10,
        "targetWeeks": 12,
        "inferPrerequisites": True,
    }
    resp = client.post("/analyze-profile", json=payload)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["overview"]["analysisMode"] == "resume_only"
    assert data["overview"]["targetRole"] == "Career Discovery (Resume-Only)"

    recommended_roles = [r["role"].lower() for r in data["insights"]["recommendedRoles"]]
    assert len(recommended_roles) >= 1
    assert any(
        any(kw in role for kw in ("ai", "data", "ml", "machine learning", "research", "software"))
        for role in recommended_roles
    ), f"Expected AI/Data/SWE career paths, got {recommended_roles}"

    projects = data["insights"]["projectRecommendations"]
    assert 3 <= len(projects) <= 4
    for proj in projects:
        _assert_project_shape(proj)

    _assert_timeline_shape(data["insights"]["weeklyTimeline"], expected_hours_per_week=10, expected_weeks=12)
    _assert_interview_prep_shape(data["insights"]["interviewPrep"])


def test_analyze_profile_ps_example_2_full_stack_target() -> None:
    payload = {
        "name": "Diya",
        "education": "B.Tech Computer Science",
        "interests": ["Web Applications", "Product Engineering"],
        "currentSkills": ["HTML", "CSS", "JavaScript"],
        "targetRole": "Full Stack Developer",
        "experienceLevel": "beginner",
        "hoursPerWeek": 12,
        "targetWeeks": 10,
        "inferPrerequisites": True,
    }
    resp = client.post("/analyze-profile", json=payload)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["overview"]["analysisMode"] == "jd_comparison"
    assert "full stack" in data["overview"]["targetRole"].lower() or "full stack" in data["overview"]["targetRole"].lower()

    hard_gap_names = {g["name"].lower() for g in data["skills"]["hard"]}
    critical_gap_names = {g["name"].lower() for g in data["insights"]["criticalGaps"]}
    all_gap_names = hard_gap_names | critical_gap_names
    assert any(
        any(kw in gap for kw in ("react", "node", "sql", "database", "backend", "api", "typescript", "python"))
        for gap in all_gap_names
    ), f"Expected Full Stack backend/React/database gaps, got {all_gap_names}"

    projects = data["insights"]["projectRecommendations"]
    assert 3 <= len(projects) <= 4
    for proj in projects:
        _assert_project_shape(proj)

    _assert_timeline_shape(data["insights"]["weeklyTimeline"], expected_hours_per_week=12, expected_weeks=10)
    _assert_interview_prep_shape(data["insights"]["interviewPrep"])
