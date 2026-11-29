from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import networkx as nx

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_SRC = REPO_ROOT / "pipeline" / "skillforge Ai" / "skillforge Ai"
if str(PIPELINE_SRC) not in sys.path:
    sys.path.insert(0, str(PIPELINE_SRC))


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


lay1 = _load_module("m2_lay1", PIPELINE_SRC / "module2" / "module2_Keyword" / "lay1.py")
combine = _load_module("m2_combine", PIPELINE_SRC / "module2" / "combine.py")
gapengine = _load_module("m4_gapengine", PIPELINE_SRC / "module4" / "gapengine.py")
profession_mapper = _load_module("m5_mapper", PIPELINE_SRC / "module5" / "profession_mapper.py")
graph_info = _load_module("m6_graph_info", PIPELINE_SRC / "module6" / "graph_info.py")
reasoning_engine = _load_module("m8_reasoning", PIPELINE_SRC / "module8" / "reasoning_engine.py")


def test_keyword_evidence_preserved_in_combine() -> None:
    taxonomy_path = REPO_ROOT / "pipeline" / "skill_taxonomy_500plus(1).json"
    extractor = lay1.LayerAExtractor(str(taxonomy_path))
    text = (
        "Skills\nPython, SQL\n"
        "Projects\nBuilt a Python data pipeline for ETL and SQL analytics."
    )
    kw = extractor.run(text)
    assert "python" in kw
    assert len(kw["python"]["evidence"]) >= 1
    assert len(kw["python"]["evidence"]) <= 3

    merged = combine._merge_skill_payloads(kw, {})
    scored = combine._build_final_scores(merged)
    assert scored["python"]["evidence"] == kw["python"]["evidence"]


def test_gap_engine_non_negative_and_level_normalization() -> None:
    resume_data = {
        "python": {"resulting_score": 8.0, "category": "hard_skill"},
        "__meta__": {"candidate_level_profile": {"candidate_level": "entry", "candidate_level_rank": 0}},
    }
    jd_data = {
        "python": {"weight": 5.0, "category": "hard_skill", "experience_years": 2},
        "kubernetes": {"weight": 8.0, "category": "hard_skill", "experience_years": 4, "phrase": "required"},
        "__meta__": {"jd_level_profile": {"jd_level": "senior", "jd_level_rank": 2}},
    }
    gaps = gapengine.build_gap_json(resume_data, jd_data)
    assert gaps["python"]["gap_score"] == 0.0
    assert gaps["python"]["surplus_score"] > 0.0
    assert gaps["python"]["status"] == "matched"
    assert gaps["kubernetes"]["status"] == "missing"
    assert gaps["kubernetes"]["level_normalization_applied"] is True
    assert gaps["kubernetes"]["level_normalization_factor"] == 0.72
    assert gaps["kubernetes"]["gap_score"] >= 0.0


def test_profession_mapper_dataset_valid_and_graphs_acyclic() -> None:
    dataset_path = PIPELINE_SRC / "module5" / "profession_mapping_engine_dataset_v7.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    resume_data = {
        "python": {"resulting_score": 8.5, "confidence": 0.95, "mentions": 3, "contexts": ["experience"], "category": "hard_skill", "taxonomy_category": "Programming"},
        "machine learning": {"resulting_score": 7.5, "confidence": 0.9, "mentions": 2, "contexts": ["project"], "category": "hard_skill", "taxonomy_category": "Machine Learning"},
    }
    mapping = profession_mapper.build_profession_mapping(resume_data, dataset)
    assert mapping["validation"]["is_valid"] is True
    assert len(mapping["top_roles"]) == 3

    gap_data = {
        "deep learning": {"resume_score": 0.0, "jd_score": 7.0, "gap_score": 7.0, "level": "Critical Gap", "action": "top priority", "category": "hard_skill"},
        "docker": {"resume_score": 0.0, "jd_score": 5.0, "gap_score": 5.0, "level": "Moderate Gap", "action": "important", "category": "hard_skill"},
    }
    engine = graph_info.GraphEngine(dataset=dataset, gap_data=gap_data, profession_data=mapping)
    roadmap = engine.run()
    assert nx.is_directed_acyclic_graph(engine.G)
    assert roadmap["verified_prerequisites_count"] >= 1
    assert len(roadmap["jd_requirement_roadmap"]["roadmap_details"]) >= 1

    reasoning = reasoning_engine.ReasoningEngine(
        gap_data=gap_data,
        profession_data=mapping,
        roadmap_data=roadmap,
    ).build_payload()
    assert reasoning["jd_qualification_assessment"]["verdict"] in {"matched", "qualified", "not_qualified"}
    assert len(reasoning["verified_prerequisites_reasoning"]) == roadmap["verified_prerequisites_count"]
    assert roadmap["recommended_track_type"] == "jd_requirement"
    assert roadmap["graph"] == roadmap["jd_requirement_roadmap"]["graph"]


def test_candidate_scoring_monotonic_across_seniority_tiers() -> None:
    def _score_tier(contexts: list[str], mentions: int, months: float) -> float:
        merged = {
            "python": {
                "skill": "python",
                "mentions": mentions,
                "contexts": set(contexts),
                "source": {"keyword", "semantic"},
                "keyword_confidence": 0.95,
                "semantic_confidence": 0.9,
                "category": "hard_skill",
                "taxonomy_category": "Programming",
                "sub_category": "General",
                "evidence": [],
            }
        }
        return combine._build_final_scores(merged, experience_months=months)["python"]["resulting_score"]

    senior_6yr = _score_tier(["experience", "project", "skills"], 4, 72.0)
    mid_2yr = _score_tier(["experience", "project"], 3, 24.0)
    intern_2mo = _score_tier(["experience", "project"], 2, 2.0)
    project_only = _score_tier(["project"], 2, 0.0)
    skills_only = _score_tier(["skills"], 1, 0.0)

    assert 10.0 >= senior_6yr > mid_2yr > intern_2mo > project_only > skills_only > 0.0


def test_overlapping_experience_intervals_merged_and_fte_weighted() -> None:
    synthetic_resume = (
        "EXPERIENCE\n"
        "Research Assistant (Part-time)\n"
        "Jan 2024 - May 2025\n"
        "Built data pipelines.\n\n"
        "Summer Intern, Acme Corp\n"
        "May 2024 - Aug 2024\n"
        "Built APIs.\n\n"
        "Summer Intern, Beta Inc\n"
        "May 2025 - Aug 2025\n"
        "Built dashboards.\n\n"
        "EDUCATION\n"
        "B.Tech Computer Science\n"
    )
    profile = combine._infer_candidate_level_profile(None, {}, raw_text=synthetic_resume)
    assert profile["estimated_experience_months"] < 24.0
    assert profile["candidate_level"] == "entry"


def test_bare_skills_prereq_rejected_and_project_prereq_decays() -> None:
    from shared.prerequisites import infer_implied_prerequisites

    bare_skills = {
        "pytorch": {"resulting_score": 3.0, "confidence": 0.85, "contexts": ["skills"]},
        "kubernetes": {"resulting_score": 3.0, "confidence": 0.85, "contexts": ["skills"]},
    }
    _, bare_verified = infer_implied_prerequisites(bare_skills, {})
    assert bare_verified == []

    project_skills = {
        "pytorch": {"resulting_score": 4.2, "confidence": 0.9, "contexts": ["project"]},
    }
    enriched, proj_verified = infer_implied_prerequisites(
        project_skills,
        {"python": [{"skill": "pytorch"}], "algorithms": [{"skill": "python"}]},
    )
    assert any(item["raw_skill"] == "python" for item in proj_verified)
    assert enriched["python"]["resulting_score"] > enriched["algorithms"]["resulting_score"]


def test_cpp_corporate_words_or_clauses_and_apis_not_java() -> None:
    from shared.prerequisites import infer_implied_prerequisites

    taxonomy_path = REPO_ROOT / "pipeline" / "skill_taxonomy_500plus(1).json"
    extractor = lay1.LayerAExtractor(str(taxonomy_path))

    # (b) "C++" must NOT extract "c"
    cpp_kw = extractor.run("Skills\nPython, JavaScript, C++, Go, SQL\n")
    assert "c++" in cpp_kw
    assert "c" not in cpp_kw

    # (c) corporate nouns/adjectives ("cross-functional teams", "global organization", "curious")
    # must NOT appear as hard skills
    corp_kw = extractor.run(
        "About Us\nWe are a global organization collaborating with cross-functional teams. "
        "We want someone who's curious and has strong attention to detail.\n"
    )
    for key, payload in corp_kw.items():
        if key.startswith("__") or not isinstance(payload, dict):
            continue
        assert key not in {"teams", "microsoft teams"}
        if key in {"curiosity", "organization", "attention to detail"}:
            assert payload.get("category") == "soft_skill"

    # (e) "apis" must NEVER imply "java"
    apis_only = {"apis": {"resulting_score": 5.0, "confidence": 0.9, "contexts": ["project"]}}
    _, apis_verified = infer_implied_prerequisites(apis_only, {})
    assert all(p.get("raw_skill") != "java" for p in apis_verified)

    # (d) "at least one programming language such as Java, C++, Python" does not penalize java when python/c++ matched
    resume_data = {
        "python": {"resulting_score": 7.5, "category": "hard_skill"},
        "c++": {"resulting_score": 6.5, "category": "hard_skill"},
        "__meta__": {"candidate_level_profile": {"candidate_level": "entry", "candidate_level_rank": 0}},
    }
    or_phrase = "Proficient in at least one programming language such as Java, C++, Python."
    jd_data = {
        "java": {"weight": 6.0, "category": "hard_skill", "phrase": or_phrase},
        "python": {"weight": 6.0, "category": "hard_skill", "phrase": or_phrase},
        "c++": {"weight": 6.0, "category": "hard_skill", "phrase": or_phrase},
        "__meta__": {
            "jd_level_profile": {"jd_level": "entry", "jd_level_rank": 0},
        },
    }
    gaps = gapengine.build_gap_json(resume_data, jd_data)
    assert gaps["java"]["gap_score"] == 0.0
    assert gaps["java"]["status"] == "matched"
