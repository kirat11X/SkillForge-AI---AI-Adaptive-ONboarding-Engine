"""CLI wrapper to generate Module 2 semantic skill JSON using the shared SemanticPipeline."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Dict


SEMANTIC_DIR = Path(__file__).resolve().parent
MODULE2_ROOT = SEMANTIC_DIR.parent
PROJECT_ROOT = MODULE2_ROOT.parent
REPO_ROOT = PROJECT_ROOT.parents[1]
DEFAULT_RESUME_PDF = REPO_ROOT / "main_Resume-2.pdf"
DEFAULT_OUTPUT_PATH = REPO_ROOT / "output" / "resume" / "module_2" / "B" / "layer_a_semantic_resume.json"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from shared.embedding_utils import get_model_device  # noqa: E402
from shared.semantic_pipeline import SemanticPipeline, flatten_sections  # noqa: E402
from shared.taxonomy import CANONICAL_TAXONOMY_PATH, SkillTaxonomy  # noqa: E402


DEFAULT_TAXONOMY_PATH = CANONICAL_TAXONOMY_PATH
os.environ.setdefault("SKILL_TAXONOMY_PATH", str(DEFAULT_TAXONOMY_PATH))


def _load_module1_parser():
    parser_path = PROJECT_ROOT / "module_1_Parse_extractor" / "main_extraction.py"
    if not parser_path.exists():
        raise FileNotFoundError(f"Module 1 parser not found: {parser_path}")
    spec = importlib.util.spec_from_file_location("module1_main_extraction", parser_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load parser module from {parser_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate Module 2 semantic skill JSON using the shared SemanticPipeline."
    )
    parser.add_argument("text_file_pos", nargs="?", type=Path, default=None)
    parser.add_argument("taxonomy_pos", nargs="?", type=Path, default=None)
    parser.add_argument("output_pos", nargs="?", type=Path, default=None)
    parser.add_argument("--resume-pdf", type=Path, default=None)
    parser.add_argument("--resume-json", type=Path, default=None)
    parser.add_argument("--text-file", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--taxonomy", type=Path, default=None)
    parser.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    return parser.parse_args()


def _resolve_input_source(args: argparse.Namespace) -> tuple[str, Dict[str, str], str]:
    chosen_sources = [bool(args.resume_pdf), bool(args.resume_json), bool(args.text_file)]
    if sum(chosen_sources) > 1:
        raise ValueError("Use only one input source: --resume-pdf OR --resume-json OR --text-file.")

    if args.resume_json:
        if not args.resume_json.exists():
            raise FileNotFoundError(f"Resume JSON not found: {args.resume_json}")
        payload = json.loads(args.resume_json.read_text(encoding="utf-8"))
        return str(payload.get("raw_text", "")), flatten_sections(payload.get("sections", {})), str(args.resume_json)

    if args.text_file:
        if not args.text_file.exists():
            raise FileNotFoundError(f"Text file not found: {args.text_file}")
        return args.text_file.read_text(encoding="utf-8", errors="ignore"), {}, str(args.text_file)

    resume_pdf = args.resume_pdf or DEFAULT_RESUME_PDF
    if not resume_pdf.exists():
        raise FileNotFoundError(f"Resume PDF not found: {resume_pdf}")

    module1 = _load_module1_parser()
    resume_data = module1.parse_resume(str(resume_pdf))
    return str(resume_data.get("raw_text", "")), flatten_sections(resume_data.get("sections", {})), str(resume_pdf)


def main() -> None:
    args = _parse_args()
    if args.text_file is None and args.text_file_pos is not None:
        args.text_file = args.text_file_pos
    if args.taxonomy is None:
        args.taxonomy = args.taxonomy_pos or DEFAULT_TAXONOMY_PATH
    if args.output is None:
        args.output = args.output_pos or DEFAULT_OUTPUT_PATH
    if args.device in {"cpu", "cuda"}:
        os.environ["MODULE2_SEMANTIC_DEVICE"] = args.device

    raw_text, section_texts, input_path = _resolve_input_source(args)
    taxonomy = SkillTaxonomy.from_file(args.taxonomy)
    pipeline = SemanticPipeline(taxonomy=taxonomy)
    final_output = pipeline.build_semantic_payload(
        raw_text=raw_text,
        sections=section_texts,
        input_path=input_path,
        taxonomy=taxonomy,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(final_output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote semantic skill JSON to: {args.output}")
    print(f"Detected skills: {final_output['__meta__']['skills_count']}")
    print(f"Semantic device: {get_model_device()}")
    print(f"CGPA: {final_output['__cgpa__']}")


if __name__ == "__main__":
    main()
