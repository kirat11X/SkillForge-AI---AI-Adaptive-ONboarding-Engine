import argparse
import sys
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
PIPELINE_ROOT = Path("skillforge Ai") / "skillforge Ai"
SKILLFORGE_ROOT = PROJECT_DIR / PIPELINE_ROOT
if str(SKILLFORGE_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILLFORGE_ROOT))

from inprocess_pipeline import run_pipeline_inprocess  # noqa: E402

INPUT_RESUME = Path("main_Resume-2.pdf")
INPUT_JOB_DESC = Path("System Software Engineer.pdf")
OUTPUT_DIR = Path("output")


def _repo_path(path: Path | str) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate.resolve()
    return (PROJECT_DIR / candidate).resolve()


def _require_exists(path: Path | str, label: str, *, require_file: bool = False) -> Path:
    resolved_path = _repo_path(path)
    if not resolved_path.exists():
        raise FileNotFoundError(f"{label} not found: {resolved_path}")
    if require_file and not resolved_path.is_file():
        raise ValueError(f"{label} must be a file: {resolved_path}")
    return resolved_path


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the full SkillForge AI pipeline.")
    parser.add_argument("--resume", type=Path, default=INPUT_RESUME, help=f"Resume input path. Default: {INPUT_RESUME}")
    parser.add_argument(
        "--job-desc",
        type=Path,
        default=INPUT_JOB_DESC,
        help=f"Job description input path. Default: {INPUT_JOB_DESC}",
    )
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR, help=f"Output directory. Default: {OUTPUT_DIR}")
    return parser.parse_args()


def run_pipeline(input_dir_resume, input_dir_job_desc, output_dir):
    resolved_resume = _require_exists(input_dir_resume, "Resume input", require_file=True)
    resolved_job_desc = (
        _require_exists(input_dir_job_desc, "Job description input", require_file=True)
        if input_dir_job_desc is not None
        else None
    )
    resolved_output_dir = _repo_path(output_dir)

    return run_pipeline_inprocess(
        resume_path=resolved_resume,
        jd_path=resolved_job_desc,
        output_dir=resolved_output_dir,
    )


if __name__ == "__main__":
    args = _parse_args()
    run_pipeline(args.resume, args.job_desc, args.output_dir)
