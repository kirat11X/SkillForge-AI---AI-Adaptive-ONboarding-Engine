from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_SRC = REPO_ROOT / "pipeline" / "skillforge Ai" / "skillforge Ai"
if str(PIPELINE_SRC) not in sys.path:
    sys.path.insert(0, str(PIPELINE_SRC))

spec = importlib.util.spec_from_file_location(
    "jd_scoring_pipeline",
    PIPELINE_SRC / "module_3_jd" / "jd_req" / "run_jd_scoring_pipeline.py",
)
assert spec is not None and spec.loader is not None
jd_scoring = importlib.util.module_from_spec(spec)
sys.modules["jd_scoring_pipeline"] = jd_scoring
spec.loader.exec_module(jd_scoring)


def test_find_global_years_ignores_company_history_boilerplate() -> None:
    jd_text = (
        "NVIDIA has been transforming computer graphics, PC gaming, and accelerated "
        "computing for more than 25 years. "
        "What we need to see: 2+ years of experience with Embedded Software, C++, and Python."
    ).lower()
    assert jd_scoring._find_global_years(jd_text) == 2


def test_find_global_years_returns_none_when_only_boilerplate_present() -> None:
    jd_text = (
        "Our company has a rich history of 30 years serving enterprise customers worldwide. "
        "Strong knowledge of Python and SQL."
    ).lower()
    assert jd_scoring._find_global_years(jd_text) is None


def test_find_global_years_caps_unrealistic_values() -> None:
    jd_text = "Required experience: 20+ years of experience in distributed systems."
    assert jd_scoring._find_global_years(jd_text.lower()) is None


def test_jd_scoring_monotonic_no_premature_saturation() -> None:
    mandatory_5yr = jd_scoring.score_jd_skill(
        phrase_weight=jd_scoring.PHRASE_WEIGHTS["mandatory"],
        section_multiplier=jd_scoring.JD_SECTION_MULTIPLIERS["required"],
        mention_count=2,
        local_years=5,
        confidence=0.9,
    )
    required_2yr = jd_scoring.score_jd_skill(
        phrase_weight=jd_scoring.PHRASE_WEIGHTS["required"],
        section_multiplier=jd_scoring.JD_SECTION_MULTIPLIERS["required"],
        mention_count=1,
        local_years=2,
        confidence=0.9,
    )
    preferred_0yr = jd_scoring.score_jd_skill(
        phrase_weight=jd_scoring.PHRASE_WEIGHTS["preferred"],
        section_multiplier=jd_scoring.JD_SECTION_MULTIPLIERS["preferred"],
        mention_count=1,
        local_years=None,
        confidence=0.9,
    )
    assert mandatory_5yr < 10.0
    assert mandatory_5yr > required_2yr > preferred_0yr > 0.0
