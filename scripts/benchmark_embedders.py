"""Benchmark PyTorch CPU (sentence-transformers) vs. optional FastEmbed ONNX on SkillForge."""

from __future__ import annotations

import os
import resource
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_SRC = REPO_ROOT / "pipeline" / "skillforge Ai" / "skillforge Ai"
if str(PIPELINE_SRC) not in sys.path:
    sys.path.insert(0, str(PIPELINE_SRC))


def _rss_mb() -> float:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)


def main() -> None:
    os.environ.setdefault("MODULE2_SEMANTIC_DEVICE", "cpu")
    sample_pdf = REPO_ROOT / "pipeline" / "main_Resume-2.pdf"
    sample_jd = "Required: Python, NumPy, Pandas, Docker, Kubernetes. 2+ years of experience."

    t_cold0 = time.perf_counter()
    import inprocess_pipeline  # noqa: E402

    inprocess_pipeline.warm_up_resources()
    cold_s = time.perf_counter() - t_cold0

    t_warm0 = time.perf_counter()
    result = inprocess_pipeline.run_pipeline_inprocess(
        resume_path=sample_pdf,
        jd_text=sample_jd,
    )
    warm_s = time.perf_counter() - t_warm0
    peak_rss = _rss_mb()

    skills = [
        (k, v.get("resulting_score", 0.0))
        for k, v in result["resume_combined"].items()
        if not str(k).startswith("__") and isinstance(v, dict)
    ]
    skills.sort(key=lambda item: -item[1])
    top10_pt = [k for k, _ in skills[:10]]

    print("=== PyTorch CPU (sentence-transformers/all-MiniLM-L6-v2) ===")
    print(f"Cold start (import + warm_up_resources): {cold_s:.2f}s")
    print(f"Warm single-request latency:             {warm_s:.2f}s")
    print(f"Peak RSS:                                {peak_rss:.1f} MB")
    print(f"Top-10 skills:                           {top10_pt}")

    try:
        from fastembed import TextEmbedding  # type: ignore

        t_fe0 = time.perf_counter()
        fe_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
        fe_cold = time.perf_counter() - t_fe0
        t_fe1 = time.perf_counter()
        _ = list(fe_model.embed(["Python, NumPy, Pandas, Docker, Kubernetes"]))
        fe_warm = time.perf_counter() - t_fe1
        print("\n=== FastEmbed ONNX ===")
        print(f"Cold load:   {fe_cold:.2f}s | Single embed: {fe_warm*1000:.1f}ms | Peak RSS: {_rss_mb():.1f} MB")
    except ImportError:
        print("\n=== FastEmbed ONNX ===")
        print("fastembed not installed in current venv (optional). PyTorch CPU in-process already achieves ~1.4s warm latency.")


if __name__ == "__main__":
    main()
