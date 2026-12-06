from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import docx
import numpy as np
import pytest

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


lay1 = _load_module("m2_lay1_sections", PIPELINE_SRC / "module2" / "module2_Keyword" / "lay1.py")
inproc = _load_module("inprocess_pipeline_test", PIPELINE_SRC / "inprocess_pipeline.py")


def test_structured_sections_and_tables_assign_exact_contexts() -> None:
    taxonomy_path = REPO_ROOT / "pipeline" / "skill_taxonomy_500plus(1).json"
    extractor = lay1.LayerAExtractor(str(taxonomy_path))
    sections = {
        "skills": ["Docker", "SQL"],
        "projects": ["Built a FastAPI service"],
        "experience": ["Deployed Kubernetes clusters"],
    }
    tables = [
        {"headers": ["Skill", "Years"], "rows": [{"Skill": "PostgreSQL", "Years": "2"}]},
    ]
    out = extractor.run("raw fallback text", sections=sections, tables=tables)
    assert "project" in out["fastapi"]["contexts"]
    assert "experience" in out["kubernetes"]["contexts"]
    assert "skills" in out["docker"]["contexts"]
    assert "skills" in out["postgresql"]["contexts"]


def test_npz_skill_store_cache_roundtrip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SKILLFORGE_CACHE_DIR", str(tmp_path))
    import module2.module2_semantic.semantic_matcher as sm

    monkeypatch.setattr(sm, "_SKILL_STORE", None)
    monkeypatch.setattr(
        sm,
        "embed_sentences",
        lambda texts: [np.ones(4, dtype=np.float32) for _ in texts],
    )
    first = sm.get_skill_store(["python", "sql"])
    assert list(tmp_path.glob("skill_store_*.npz"))

    monkeypatch.setattr(sm, "_SKILL_STORE", None)

    def _should_not_embed(_texts):
        raise AssertionError("embed_sentences should not be called on cache hit")

    monkeypatch.setattr(sm, "embed_sentences", _should_not_embed)
    second = sm.get_skill_store(["python", "sql"])
    assert second.skills == first.skills
    assert np.allclose(second.variant_matrix, first.variant_matrix)


def test_inprocess_pipeline_jd_text_and_resume_only(tmp_path: Path) -> None:
    resume_docx = tmp_path / "resume.docx"
    doc = docx.Document()
    doc.add_paragraph("Skills")
    doc.add_paragraph("Python, FastAPI, Docker, SQL")
    doc.add_paragraph("Projects")
    doc.add_paragraph("- Built REST APIs with FastAPI and PostgreSQL.")
    doc.save(str(resume_docx))

    jd_res = inproc.run_pipeline_inprocess(
        resume_path=resume_docx,
        jd_text="Required Skills: Python, Kubernetes, Docker. 2+ years of experience.",
    )
    assert jd_res["mode"] == "jd_comparison"
    assert "kubernetes" in jd_res["gap_data"]
    assert 1 <= len(jd_res["mapping_data"]["top_roles"]) <= 3
    assert jd_res["reasoning_data"]["jd_qualification_assessment"]["verdict"] in {
        "matched",
        "qualified",
        "not_qualified",
    }

    disc_res = inproc.run_pipeline_inprocess(resume_path=resume_docx)
    assert disc_res["mode"] == "resume_only"
    assert 1 <= len(disc_res["mapping_data"]["top_roles"]) <= 3
    assert len(disc_res["resources_data"]["profession_resources"]) >= 1


def test_prerequisite_inference_toggle_pytorch_to_numpy_pandas(tmp_path: Path) -> None:
    resume_txt = tmp_path / "pytorch_resume.txt"
    resume_txt.write_text(
        "Skills\nPyTorch\n\nExperience\nML Engineer | Jan 2023 - Present\n- Built deep neural networks in PyTorch.",
        encoding="utf-8",
    )
    jd = "Required: Python, NumPy, Pandas, PyTorch."

    with_prereqs = inproc.run_pipeline_inprocess(resume_path=resume_txt, jd_text=jd, infer_prerequisites=True)
    assert with_prereqs["gap_data"]["numpy"]["status"] in {"matched", "partial_match"}
    assert with_prereqs["gap_data"]["pandas"]["status"] in {"matched", "partial_match"}
    assert with_prereqs["gap_data"]["numpy"]["resume_score"] > 0.0
    assert with_prereqs["gap_data"]["pandas"]["resume_score"] > 0.0
    prereq_names = {p["raw_skill"] for p in with_prereqs["roadmap_data"]["verified_prerequisites"]}
    assert {"numpy", "pandas", "python"}.issubset(prereq_names)

    strict_only = inproc.run_pipeline_inprocess(resume_path=resume_txt, jd_text=jd, infer_prerequisites=False)
    assert strict_only["gap_data"]["numpy"]["status"] == "missing"
    assert strict_only["gap_data"]["pandas"]["status"] == "missing"
    assert strict_only["gap_data"]["numpy"]["resume_score"] == 0.0
    assert strict_only["roadmap_data"]["verified_prerequisites"] == []
    assert strict_only["reasoning_data"]["verified_prerequisites_reasoning"] == []

    excluded_pandas = inproc.run_pipeline_inprocess(
        resume_path=resume_txt,
        jd_text=jd,
        infer_prerequisites=True,
        excluded_prerequisites=["pandas"],
    )
    assert excluded_pandas["gap_data"]["numpy"]["status"] in {"matched", "partial_match"}
    assert excluded_pandas["gap_data"]["numpy"]["resume_score"] > 0.0
    assert excluded_pandas["gap_data"]["pandas"]["status"] == "missing"
    assert excluded_pandas["gap_data"]["pandas"]["resume_score"] == 0.0
    excluded_names = {p["raw_skill"] for p in excluded_pandas["roadmap_data"]["verified_prerequisites"]}
    assert "numpy" in excluded_names
    assert "pandas" not in excluded_names


def test_shared_canonical_taxonomy_and_singleton_model() -> None:
    import json
    import module2.module2_semantic.embedding_utils as m2_emb
    import module2.module2_semantic.semantic_matcher as m2_sm
    import shared.embedding_utils as sh_emb
    import shared.semantic_matcher as sh_sm

    assert inproc.RESUME_TAXONOMY_PATH == inproc.JD_TAXONOMY_PATH
    taxonomy_data = json.loads(inproc.RESUME_TAXONOMY_PATH.read_text(encoding="utf-8"))
    assert len(taxonomy_data["skills"]) >= 20000
    assert len(inproc.RESUME_SKILLS) >= 20000
    assert inproc.get_resume_skill_store is inproc.get_jd_skill_store
    assert m2_emb is sh_emb
    assert m2_sm is sh_sm
