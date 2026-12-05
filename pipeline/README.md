# SkillForge AI — Core 8-Module Intelligence Pipeline

SkillForge AI is an explainable onboarding and skill-gap engine that converts resumes, job descriptions, and student profiles into dependency-aware learning paths with deterministic JSON contracts and traceable reasoning.

> From document parsing to graph-scheduled roadmaps, curated resources, and exact budget optimization — modular, OOD-structured, and CPU-friendly.

---

## Architecture Overview

All 8 modules run cleanly in memory through [`SkillForgePipeline`](skillforge%20Ai/skillforge%20Ai/inprocess_pipeline.py) (`inprocess_pipeline.py`) or via the CLI wrapper [`run_pipeline.py`](run_pipeline.py), built over shared OOD infrastructure in [`shared/`](skillforge%20Ai/skillforge%20Ai/shared/).

```mermaid
flowchart LR
    A[Resume PDF/DOCX] --> B[Module 1: ResumeParser]
    J[Job Description PDF/DOCX/Text] --> K[Module 3: JobDescriptionParser]

    B --> C[Module 2A: LayerAExtractor]
    B --> D[Module 2B: SemanticPipeline]
    C --> E[Module 2C: SkillScoreCombiner]
    D --> E

    K --> L[Module 3: JDRequirementScorer]

    E --> P[Module 5: ProfessionMapper]
    E --> O[Module 4: GapAnalyzer]
    L --> O

    O --> Q[Module 6: GraphEngine + PCKPOptimizer]
    P --> Q
    Q --> R[Module 7: LearningResourceLayer + ProjectRecommender]
    R --> S([Module 8: ReasoningEngine])
```

### Shared OOD Layer (`skillforge Ai/skillforge Ai/shared/`)

- `taxonomy.py` (`SkillTaxonomy`): Single source of truth for the canonical 1,564-skill inventory (1,575 taxonomy entries in `skill_taxonomy_500plus(1).json`), alias normalization, and precedence-configurable term lookup (`build_term_index`).
- `doc_parser.py` (`SectionedDocumentParser`): Base PDF/DOCX extractor (`pypdf` + `pdfplumber` + `python-docx` with `iter_inner_content()`, DrawingML textbox parsing, ZIP-bomb/Zip-Slip guards, hyperlinks, and tables).
- `embedding_utils.py`, `similarity.py`, `semantic_matcher.py`: Singleton `SentenceTransformer("all-MiniLM-L6-v2")` loader, vectorized NumPy cosine similarity, and `.npz`-cached taxonomy embedding store (`SkillStore`).
- `fusion.py` (`SkillSignalFusion`) & `semantic_pipeline.py` (`SemanticPipeline`): Unified keyword + semantic signal fusion reused by both Resume (`Module 2`) and JD (`Module 3`) pipelines.
- `prerequisites.py`: Implied prerequisite inference (`infer_implied_prerequisites`) over the domain skill DAG.
- `resource_catalog.py` (`ResourceCatalog`): Shared alias resolution, synthetic placeholder filtering, fallback buckets, and multi-source resource curation used by Modules 6 and 7.
- `utils.py`: Shared numeric helpers, phrase regex compiler, and CGPA extraction (`extract_cgpa`).

---

## Module Breakdown

### Module 1: Resume Parse Extraction (`module_1_Parse_extractor/main_extraction.py`)
- Class: `ResumeParser(SectionedDocumentParser)` (plus `parse_resume`, `split_sections`).
- Extracts normalized raw text, sectioned lists (`skills`, `projects`, `experience`, `education`, `achievements`, `leadership_roles`), hyperlinks, and tables from PDF/DOCX inputs.

### Module 2: Resume Skill Extraction & Strength Scoring
- **2A Keyword (`module2/module2_Keyword/lay1.py` — `LayerAExtractor`):** Fast token n-gram matcher over `SkillTaxonomy` with section/table context tracking and evidence snippet extraction.
- **2B Semantic (`shared/semantic_pipeline.py` — `SemanticPipeline` + shims in `module2/module2_semantic/`):** Sentence/phrase embeddings matched against the `.npz` skill store, fused with keyword signals via `SkillSignalFusion`.
- **2C Fusion & Experience Strength (`module2/combine.py` — `SkillScoreCombiner`):** Merges keyword + semantic evidence (`0.6 * kw + 0.4 * sem`), infers candidate seniority via calendar-union FTE experience estimation and CGPA scaling, and computes bounded `[0, 10]` strength scores (`resulting_score`).

### Module 3: JD Parsing & Requirement Scoring (`module_3_jd/`)
- **Parser (`module_3_jd/main_extraction.py` — `JobDescriptionParser`, wrapper `run_jd_parser.py`):** Extracts JD sections (`required_skills`, `preferred_skills`, `responsibilities`, `qualifications`, `experience`, `education`, etc.) and builds `resulting_text`.
- **Scorer (`module_3_jd/jd_req/run_jd_scoring_pipeline.py` — `JDRequirementScorer`):** Reuses canonical `LayerAExtractor` (`override_aliases=True, include_patterns=False`) and `SemanticPipeline` (no duplicate `module2_*` copies), weighting priority phrases (`mandatory`, `must have`, `required`, `preferred`, `good to have`) and boilerplate-filtered experience years.

### Module 4: Gap Extraction Engine (`module4/gapengine.py`)
- Class: `GapAnalyzer` (`build_gap_json`).
- Applies candidate-vs-JD level normalization, OR-clause satisfaction (`"Python, Bash, or Go"`), false-positive filtering, and emits **non-negative** deficit magnitudes:

```json
{
  "kubernetes": {
    "resume_score": 1.6,
    "jd_score": 4.23,
    "direct_gap_score": 2.63,
    "adjusted_gap_score": 2.63,
    "gap_score": 2.63,
    "surplus_score": 0.0,
    "status": "partial_match",
    "level": "Slight Gap",
    "action": "low priority",
    "category": "hard_skill"
  }
}
```

### Module 5: Profession Mapping Engine (`module5/profession_mapper.py`)
- Class: `ProfessionMapper` (`build_profession_mapping`) against `profession_mapping_engine_dataset_v7.json` (57 roles).
- Evaluates weighted cosine similarity with role priors, level bias, generic-skill caps/penalties, and core-skill overlap bonuses to rank top matching professions.

### Module 6: Adaptive Path Engine & PCKP Solver (`module6/`)
- **DAG Roadmap Builder (`module6/graph_info.py` — `GraphEngine`):** Builds separate Target JD (`jd_requirement_roadmap`) and Profession (`profession_roadmaps`) topological DAGs, propagating gap pressure across prerequisite dependencies (`Priority = Gap × Importance × DependencyWeight / (Difficulty + 0.1)`).
- **Exact Budget Optimizer (`module6/pckp_optimizer.py` — `PCKPOptimizer`):** HiGHS MILP (`scipy.optimize.milp`) solver selecting maximum-value prerequisite-closed subgraphs within user hour budgets.
- **Interactive HTML Export (`module6/graph_browser.py`):** Optional PyVis HTML visualization writer used during CLI runs.

### Module 7: Learning Resources & Portfolio Projects (`module7/`)
- **Resource Attacher (`module7/resource_layer.py` — `LearningResourceLayer`):** Composes `ResourceCatalog` to attach 2–3 curated, placeholder-filtered resources across 1,717 skill bundles (3,531 entries in `resources.json` + dataset fallbacks).
- **Portfolio Recommender (`module7/project_recommender.py` — `ProjectRecommender`):** Matches up to 4 hands-on portfolio projects from `projects.json` (36 projects) tailored to gap skills, known skills, target role, and level.

### Module 8: Reasoning & Explainability Engine (`module8/reasoning_engine.py`)
- Class: `ReasoningEngine`.
- Synthesizes `jd_qualification_assessment` (`matched`, `qualified`, `borderline`, `not_qualified` + `coverage_ratio`), `decision_perspective`, `roadmap_reasoning`, `profession_reasoning`, `gap_reasoning`, `contrast_reasoning`, and `report_text`.

---

## Running the Pipeline CLI

From the **repository root**:

```bash
.venv/bin/python pipeline/run_pipeline.py
```

Or from inside `pipeline/`:

```bash
python run_pipeline.py --resume main_Resume-2.pdf --job-desc "System Software Engineer.pdf" --output-dir /tmp/skillforge_out
```

Default paths write artifacts to `pipeline/output/` (gitignored at runtime):
- `resume/module_1/*.txt`, `resume/module_2/{A,B,Module_2_combined.json}`
- `jd/module_3/{jd_parsed_output.json,jd_resulting_text.txt,module2_Keyword,module2_semantic,COMBINED}`
- `module_4/gapengine_output.json`, `module_5/profession_mapping_output.json`
- `module_6/{adaptive_path_output.json,roadmap_jd.json,roadmap_profession.json,Graphs/*.html}`
- `module_7/learning_resources_output.json`, `module_8/{reasoning_trace_output.json,reasoning_trace.txt}`

## Local Setup

Python 3.10+ (3.11 tested) is recommended:

```bash
pip install -r "skillforge Ai/skillforge Ai/requirements.txt"
```

- Semantic modules auto-select CPU or CUDA and cache embeddings as `.npz` files for fast repeat runs.
- See [PIPELINE_SCALING.md](PIPELINE_SCALING.md) for all scoring formulas and `mapping_policy` tuning parameters.
