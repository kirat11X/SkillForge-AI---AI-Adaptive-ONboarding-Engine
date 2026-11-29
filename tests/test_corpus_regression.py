from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_SRC = REPO_ROOT / "pipeline" / "skillforge Ai" / "skillforge Ai"
if str(PIPELINE_SRC) not in sys.path:
    sys.path.insert(0, str(PIPELINE_SRC))

import inprocess_pipeline  # noqa: E402
from module5 import profession_mapper  # noqa: E402


def test_merged_dataset_and_resources_valid() -> None:
    v7 = json.loads(
        (PIPELINE_SRC / "module5" / "profession_mapping_engine_dataset_v7.json").read_text(encoding="utf-8")
    )
    resolver = profession_mapper._build_skill_resolver(v7)
    val = profession_mapper.validate_dataset(v7, resolver)
    assert val["is_valid"] is True
    assert len(v7["roles"]) >= 57
    assert "Frontend Developer" in v7["roles"]

    res7 = json.loads((PIPELINE_SRC / "module7" / "resources.json").read_text(encoding="utf-8"))
    assert len(res7) >= 1717
    assert any(item.get("url") for item in res7.get("html", []))


def test_corpus_domain_matching_and_jd_years() -> None:
    frontend_resume = REPO_ROOT / "tests" / "corpus" / "resumes" / "alex_smith_frontend.txt"
    frontend_jd = REPO_ROOT / "tests" / "corpus" / "jds" / "frontend_engineer_jd.txt"
    nvidia_jd = REPO_ROOT / "pipeline" / "System Software Engineer.pdf"

    out_fe = inprocess_pipeline.run_pipeline_inprocess(resume_path=frontend_resume, jd_path=frontend_jd)
    assert out_fe["mapping_data"]["top_roles"][0]["role"] in {"Frontend Developer", "Frontend Engineer"}
    assert out_fe["reasoning_data"]["jd_qualification_assessment"]["verdict"] in {"qualified", "matched"}

    out_nv = inprocess_pipeline.run_pipeline_inprocess(
        resume_path=REPO_ROOT / "pipeline" / "main_Resume-2.pdf",
        jd_path=nvidia_jd,
    )
    assert out_nv["jd_combined"]["__meta__"]["jd_level_profile"]["global_experience_years"] == 2

    out_devops = inprocess_pipeline.run_pipeline_inprocess(
        resume_path=REPO_ROOT / "tests" / "corpus" / "resumes" / "mlops_data_engineer.docx",
        jd_path=REPO_ROOT / "tests" / "corpus" / "jds" / "devops_engineer_jd.txt",
    )
    assert out_devops["reasoning_data"]["jd_qualification_assessment"]["coverage_ratio"] >= 0.70
    assert out_devops["reasoning_data"]["jd_qualification_assessment"]["verdict"] == "qualified"

    out_fs = inprocess_pipeline.run_pipeline_inprocess(
        resume_path=REPO_ROOT / "tests" / "corpus" / "resumes" / "john_doe_fullstack.txt",
    )
    assert out_fs["mapping_data"]["top_roles"][0]["role"] == "Full Stack Developer"

    out_sec = inprocess_pipeline.run_pipeline_inprocess(
        resume_path=REPO_ROOT / "tests" / "corpus" / "resumes" / "jordan_taylor_cybersecurity.txt",
        jd_path=REPO_ROOT / "tests" / "corpus" / "jds" / "cybersecurity_analyst_jd.txt",
    )
    assert out_sec["mapping_data"]["top_roles"][0]["role"] == "Security Analyst"
    assert out_sec["reasoning_data"]["jd_qualification_assessment"]["verdict"] in {"qualified", "matched"}
