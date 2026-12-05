"""In-process OOD orchestrator for the 8-module SkillForge AI career pipeline."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path
from threading import Lock
from typing import Any, Dict, Iterable, Optional, Tuple


SKILLFORGE_ROOT = Path(__file__).resolve().parent
PIPELINE_DIR = SKILLFORGE_ROOT.parents[1]

RESUME_TAXONOMY_PATH = PIPELINE_DIR / "skill_taxonomy_500plus(1).json"
JD_TAXONOMY_PATH = RESUME_TAXONOMY_PATH
DATASET_V7_PATH = SKILLFORGE_ROOT / "module5" / "profession_mapping_engine_dataset_v7.json"
RESOURCES_JSON_PATH = SKILLFORGE_ROOT / "module7" / "resources.json"

os.environ.setdefault("SKILL_TAXONOMY_PATH", str(RESUME_TAXONOMY_PATH))

if str(SKILLFORGE_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILLFORGE_ROOT))

from module_1_Parse_extractor.main_extraction import ResumeParser  # noqa: E402
from module_3_jd.jd_req.run_jd_scoring_pipeline import JDRequirementScorer  # noqa: E402
from module_3_jd.main_extraction import JobDescriptionParser  # noqa: E402
from module2.combine import SkillScoreCombiner  # noqa: E402
from module2.module2_Keyword.lay1 import LayerAExtractor as ResumeLayerAExtractor  # noqa: E402
from module4.gapengine import GapAnalyzer  # noqa: E402
from module5.profession_mapper import ProfessionMapper  # noqa: E402
from module6.graph_info import GraphEngine  # noqa: E402
from module7.resource_layer import LearningResourceLayer  # noqa: E402
from module8.reasoning_engine import ReasoningEngine  # noqa: E402
from shared.embedding_utils import get_model_device as get_resume_model_device  # noqa: E402
from shared.prerequisites import infer_implied_prerequisites  # noqa: E402
from shared.semantic_matcher import get_skill_store as get_resume_skill_store  # noqa: E402
from shared.semantic_matcher import get_skill_store as get_jd_skill_store  # noqa: E402
from shared.semantic_pipeline import (  # noqa: E402
    SECTION_ALIASES,
    SECTION_KEYWORD_BONUS,
    SemanticPipeline,
)
from shared.skills import SKILLS as RESUME_SKILLS  # noqa: E402
from shared.taxonomy import get_taxonomy  # noqa: E402
from shared.utils import load_json_dict  # noqa: E402


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


class SkillForgePipeline:
    """Thread-safe, lazy-cached orchestrator executing Modules 1–8 in memory."""

    def __init__(
        self,
        *,
        resume_taxonomy_path: Path = RESUME_TAXONOMY_PATH,
        jd_taxonomy_path: Path = JD_TAXONOMY_PATH,
        dataset_path: Path = DATASET_V7_PATH,
        resources_path: Path = RESOURCES_JSON_PATH,
    ) -> None:
        self.resume_taxonomy_path = Path(resume_taxonomy_path)
        self.jd_taxonomy_path = Path(jd_taxonomy_path)
        self.dataset_path = Path(dataset_path)
        self.resources_path = Path(resources_path)

        self._lock = Lock()
        self._dataset_v7: Optional[Dict[str, Any]] = None
        self._resources_data: Optional[Dict[str, Any]] = None
        self._resume_extractor: Optional[ResumeLayerAExtractor] = None
        self._jd_scorer: Optional[JDRequirementScorer] = None
        self._resume_parser = ResumeParser()
        self._jd_parser = JobDescriptionParser()
        self._combiner = SkillScoreCombiner()
        self._gap_analyzer = GapAnalyzer()

    def get_dataset_v7(self) -> Dict[str, Any]:
        """Lazily load and cache the profession mapping graph dataset."""
        if self._dataset_v7 is None:
            with self._lock:
                if self._dataset_v7 is None:
                    self._dataset_v7 = load_json_dict(self.dataset_path)
        return self._dataset_v7

    def get_resources_data(self) -> Dict[str, Any]:
        """Lazily load and cache curated learning resource overrides."""
        if self._resources_data is None:
            with self._lock:
                if self._resources_data is None:
                    self._resources_data = load_json_dict(self.resources_path)
        return self._resources_data

    def get_resume_extractor(self) -> ResumeLayerAExtractor:
        """Lazily initialize and cache the resume keyword extractor."""
        if self._resume_extractor is None:
            with self._lock:
                if self._resume_extractor is None:
                    self._resume_extractor = ResumeLayerAExtractor(str(self.resume_taxonomy_path))
        return self._resume_extractor

    def get_jd_scorer(self) -> JDRequirementScorer:
        """Lazily initialize and cache the JD requirement scorer."""
        if self._jd_scorer is None:
            with self._lock:
                if self._jd_scorer is None:
                    self._jd_scorer = JDRequirementScorer(self.jd_taxonomy_path)
        return self._jd_scorer

    def warm_up(self) -> Dict[str, Any]:
        """Preload datasets, taxonomies, and SkillStore embeddings into memory."""
        dataset = self.get_dataset_v7()
        resources = self.get_resources_data()
        self.get_resume_extractor()
        self.get_jd_scorer()
        resume_tax = get_taxonomy(str(self.resume_taxonomy_path))
        jd_tax = get_taxonomy(str(self.jd_taxonomy_path))

        semantic_warmed = False
        try:
            if importlib.util.find_spec("sentence_transformers") is not None:
                get_resume_skill_store(RESUME_SKILLS)
                get_jd_skill_store(sorted(jd_tax.canonical_to_terms.keys()) or list(resume_tax.canonical_skills))
                semantic_warmed = True
        except Exception:
            semantic_warmed = False

        return {
            "dataset_roles": len(dataset.get("roles", {})) if isinstance(dataset, dict) else 0,
            "resource_overrides": len(resources) if isinstance(resources, dict) else 0,
            "semantic_warmed": semantic_warmed,
        }

    def _parse_jd_input(
        self,
        jd_path: Path | str | None,
        jd_text: str | None,
    ) -> Tuple[Dict[str, Any], Path]:
        if jd_path is not None:
            resolved_jd = Path(jd_path).resolve()
            if not resolved_jd.is_file():
                raise FileNotFoundError(f"Job description input not found: {resolved_jd}")
            return self._jd_parser.parse(str(resolved_jd)), resolved_jd

        jd_raw = str(jd_text or "")
        jd_sections = self._jd_parser.split_sections(jd_raw)
        jd_resulting_text = JobDescriptionParser.build_resulting_text(jd_raw, jd_sections, [])
        return (
            {
                "raw_text": jd_raw,
                "resulting_text": jd_resulting_text,
                "sections": jd_sections,
                "hyperlinks": [],
                "tables": [],
            },
            Path("jd_text_input.txt"),
        )

    @staticmethod
    def _write_outputs(
        output_dir: Path,
        resume_path: Path,
        results: Dict[str, Any],
        jd_keyword_json: Dict[str, Any],
        jd_semantic_json: Dict[str, Any],
    ) -> None:
        out_m1 = output_dir / "resume" / "module_1"
        out_m2 = output_dir / "resume" / "module_2"
        out_m2_a = out_m2 / "A"
        out_m2_b = out_m2 / "B"
        out_m3 = output_dir / "jd" / "module_3"
        out_m3_combined = out_m3 / "COMBINED"
        out_m3_kw = out_m3 / "module2_Keyword"
        out_m3_sem = out_m3 / "module2_semantic"
        out_m4 = output_dir / "module_4"
        out_m5 = output_dir / "module_5"
        out_m6 = output_dir / "module_6"
        out_m6_graphs = out_m6 / "Graphs"
        out_m7 = output_dir / "module_7"
        out_m8 = output_dir / "module_8"

        for directory in (
            output_dir,
            out_m1,
            out_m2,
            out_m2_a,
            out_m2_b,
            out_m3,
            out_m3_combined,
            out_m3_kw,
            out_m3_sem,
            out_m4,
            out_m5,
            out_m6,
            out_m6_graphs,
            out_m7,
            out_m8,
        ):
            directory.mkdir(parents=True, exist_ok=True)

        (out_m1 / f"{resume_path.stem}.txt").write_text(
            str(results["resume_parsed"].get("raw_text", "")),
            encoding="utf-8",
        )
        _write_json(out_m2_a / "layer_a_keywords.json", results["resume_keywords"])
        _write_json(out_m2_b / "layer_a_semantic_resume.json", results["resume_semantic"])
        _write_json(out_m2 / "Module_2_combined.json", results["resume_combined"])

        if results["mode"] == "jd_comparison":
            (out_m3 / "jd_resulting_text.txt").write_text(
                str(results["jd_parsed"].get("resulting_text", "")),
                encoding="utf-8",
            )
            _write_json(out_m3 / "jd_parsed_output.json", results["jd_parsed"])
            _write_json(out_m3_kw / "layer_a_keywords.json", jd_keyword_json)
            _write_json(out_m3_sem / "layer_a_semantic_resume.json", jd_semantic_json)
            _write_json(out_m3_combined / "layer_a_combined_scored.json", results["jd_combined"])

        _write_json(out_m4 / "gapengine_output.json", results["gap_data"])
        _write_json(out_m5 / "profession_mapping_output.json", results["mapping_data"])
        _write_json(out_m6 / "adaptive_path_output.json", results["roadmap_data"])
        _write_json(out_m6 / "roadmap_jd.json", results["roadmap_data"].get("jd_requirement_roadmap", {}))

        profession_tracks = results["roadmap_data"].get("profession_roadmaps", [])
        first_prof_track = profession_tracks[0] if isinstance(profession_tracks, list) and profession_tracks else {}
        _write_json(out_m6 / "roadmap_profession.json", first_prof_track)

        try:
            from module6 import graph_browser

            roadmap_data = results["roadmap_data"]
            primary_track = {
                "graph": roadmap_data.get("graph", {}),
                "title": roadmap_data.get("__meta__", {}).get("primary_track_type", "primary_roadmap"),
            }
            if isinstance(primary_track.get("graph"), dict) and primary_track.get("graph"):
                graph_browser._write_graph(primary_track, out_m6_graphs / "roadmap.html")
            jd_track = roadmap_data.get("jd_requirement_roadmap", {})
            if isinstance(jd_track, dict) and jd_track:
                graph_browser._write_graph(jd_track, out_m6_graphs / "roadmap_jd.html")
            if isinstance(profession_tracks, list):
                if profession_tracks and isinstance(profession_tracks[0], dict):
                    graph_browser._write_graph(profession_tracks[0], out_m6_graphs / "roadmap_profession.html")
                for idx, track in enumerate(profession_tracks, start=1):
                    if not isinstance(track, dict):
                        continue
                    top_role = track.get("top_role", {})
                    role_name = top_role.get("role") if isinstance(top_role, dict) else None
                    suffix = graph_browser._slugify(role_name or f"profession_{idx}")
                    graph_browser._write_graph(track, out_m6_graphs / f"roadmap_profession_{idx}_{suffix}.html")
        except Exception:
            pass

        _write_json(out_m7 / "learning_resources_output.json", results["resources_data"])
        _write_json(out_m8 / "reasoning_trace_output.json", results["reasoning_data"])
        (out_m8 / "reasoning_trace.txt").write_text(
            str(results["reasoning_data"].get("report_text") or ""),
            encoding="utf-8",
        )

    def run(
        self,
        resume_path: Path | str,
        jd_path: Path | str | None = None,
        jd_text: str | None = None,
        output_dir: Path | str | None = None,
        infer_prerequisites: bool = True,
        excluded_prerequisites: Iterable[str] | None = None,
    ) -> Dict[str, Any]:
        """Run the full 8-module SkillForge AI pipeline in memory."""
        resolved_resume = Path(resume_path).resolve()
        if not resolved_resume.is_file():
            raise FileNotFoundError(f"Resume input not found: {resolved_resume}")

        # Module 1: Parse resume
        resume_parsed = self._resume_parser.parse(str(resolved_resume))
        raw_text = str(resume_parsed.get("raw_text", ""))
        sections = resume_parsed.get("sections", {})
        tables = resume_parsed.get("tables", [])

        # Module 2A/2B/2C: Keyword + semantic extraction + score combination
        resume_keywords = self.get_resume_extractor().run(raw_text, sections=sections, tables=tables)
        resume_taxonomy = get_taxonomy(str(self.resume_taxonomy_path))
        resume_semantic = SemanticPipeline(taxonomy=resume_taxonomy).build_semantic_payload(
            raw_text,
            sections,
            str(resolved_resume),
            taxonomy=resume_taxonomy,
        )
        resume_combined = self._combiner.combine(
            resume_keywords,
            resume_semantic,
            raw_text=raw_text,
        )

        dataset_v7 = self.get_dataset_v7()
        if infer_prerequisites:
            resume_for_downstream, inferred_prereqs = infer_implied_prerequisites(
                resume_combined,
                skill_graph=dataset_v7.get("skill_graph"),
                excluded_prerequisites=excluded_prerequisites,
            )
        else:
            resume_for_downstream, inferred_prereqs = resume_combined, []
        candidate_level_profile = resume_for_downstream.get("__meta__", {}).get("candidate_level_profile", {})

        # Module 3 & 4: JD comparison vs resume-only discovery
        jd_keyword_json: Dict[str, Any] = {}
        jd_semantic_json: Dict[str, Any] = {}
        has_jd_text = jd_text is not None and bool(str(jd_text).strip())

        if jd_path is not None or has_jd_text:
            mode = "jd_comparison"
            jd_parsed, jd_input_ref = self._parse_jd_input(jd_path, jd_text)
            jd_scoring_text = str(jd_parsed.get("resulting_text") or jd_parsed.get("raw_text") or "")
            jd_keyword_json, jd_semantic_json, jd_combined = self.get_jd_scorer().score(
                jd_scoring_text,
                jd_input_ref,
            )
            gap_data = self._gap_analyzer.analyze(resume_for_downstream, jd_combined)
        else:
            mode = "resume_only"
            jd_parsed = {}
            jd_combined = {}
            gap_data = {
                "__meta__": {
                    "mode": "resume_only",
                    "candidate_level_profile": candidate_level_profile,
                    "jd_level_profile": {},
                }
            }

        # Module 5–8: Profession mapping, adaptive roadmap graph, learning resources, reasoning trace
        mapping_data = ProfessionMapper(dataset_v7).map_resume(resume_for_downstream)
        roadmap_data = GraphEngine(
            dataset=dataset_v7,
            gap_data=gap_data,
            profession_data=mapping_data,
            jd_data=jd_parsed,
            infer_prerequisites=infer_prerequisites,
            precomputed_prerequisites=inferred_prereqs if infer_prerequisites else [],
        ).run()
        resources_data = LearningResourceLayer(
            adaptive_data=roadmap_data,
            dataset_data=dataset_v7,
            resource_data=self.get_resources_data(),
        ).run()
        reasoning_data = ReasoningEngine(
            gap_data=gap_data,
            profession_data=mapping_data,
            roadmap_data=roadmap_data,
            top_k=3,
        ).build_payload()

        results: Dict[str, Any] = {
            "mode": mode,
            "resume_parsed": resume_parsed,
            "resume_keywords": resume_keywords,
            "resume_semantic": resume_semantic,
            "resume_combined": resume_combined,
            "jd_parsed": jd_parsed,
            "jd_combined": jd_combined,
            "gap_data": gap_data,
            "mapping_data": mapping_data,
            "roadmap_data": roadmap_data,
            "resources_data": resources_data,
            "reasoning_data": reasoning_data,
        }

        if output_dir is not None:
            self._write_outputs(
                Path(output_dir).resolve(),
                resolved_resume,
                results,
                jd_keyword_json,
                jd_semantic_json,
            )

        return results


_DEFAULT_PIPELINE = SkillForgePipeline()


def warm_up_resources() -> Dict[str, Any]:
    """Preload datasets, taxonomies, and SkillStore embeddings into memory."""
    return _DEFAULT_PIPELINE.warm_up()


def run_pipeline_inprocess(
    resume_path: Path | str,
    jd_path: Path | str | None = None,
    jd_text: str | None = None,
    output_dir: Path | str | None = None,
    infer_prerequisites: bool = True,
    excluded_prerequisites: Iterable[str] | None = None,
) -> Dict[str, Any]:
    """Run the full SkillForge AI pipeline in memory without subprocesses or chdir."""
    return _DEFAULT_PIPELINE.run(
        resume_path=resume_path,
        jd_path=jd_path,
        jd_text=jd_text,
        output_dir=output_dir,
        infer_prerequisites=infer_prerequisites,
        excluded_prerequisites=excluded_prerequisites,
    )
