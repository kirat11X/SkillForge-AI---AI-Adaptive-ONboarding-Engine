# SkillForge AI — AI-Powered Career Development & Adaptive Onboarding Engine
SkillForge AI is an explainable career development and onboarding engine that converts resumes, job descriptions, and student profiles into personalized, role-specific learning paths. Using hybrid skill extraction, gap analysis, dependency-aware graphs, and an exact Precedence-Constrained Knapsack (PCKP) time-budget solver, it delivers adaptive roadmaps with full transparency and structured outputs.

> From resume parsing or quick student onboarding to career pathway generation, weekly schedules, portfolio projects, and interview prep — fully explainable, modular, and adaptive.

## Contents

- [Demos and presentation](#submission-links-unsaidtalks-hackathon)
- [What SkillForge delivers](#problem-statement-coverage-matrix)
- [Models and tools](#ai-models-algorithms--third-party-tools-disclosure)
- [Quick setup](#quick-setup-local-docker-ghcr--vercel-demo)
- [How the pipeline works](#end-to-end-pipeline)
- [Architecture](#architecture)
- [Pipeline modules](#module-breakdown--ood-architecture)
- [Run the full pipeline](#run-the-full-pipeline)
- [Web application and API](#website--web-interface)
- [Evaluation and design](#evaluation)
- [Implementation status and limitations](#current-implementation-status)

## At a glance

SkillForge turns a resume (or a student profile) and an optional job description into an explainable, time-aware development plan. The same analysis can be explored in the web app, run locally through the Python pipeline, or tried immediately in the offline demo.

```mermaid
flowchart LR
    A[Resume or student profile] --> B[Skill extraction]
    C[Job description] --> D[Requirement extraction]
    B --> E[Skill scoring and role matching]
    D --> F[Requirement weighting]
    E --> G[Gap analysis]
    F --> G
    G --> H[Prerequisite-aware skill graph]
    H --> I[Study-budget optimization]
    I --> J[Resources and portfolio projects]
    J --> K[Explainable roadmap and weekly plan]
```

## Submission Links (UnsaidTalks Hackathon)
- **Live Interactive Demo (Vercel):** [https://skill-forge-ai-ai-adaptive-o-nboard.vercel.app/?demo=sample-gto-intern](https://skill-forge-ai-ai-adaptive-o-nboard.vercel.app/?demo=sample-gto-intern)
- **Working Demo Video:** https://youtu.be/0GO4L-vKT48
- **Presentation (PPTX):** [SkillForge_AI_Presentation.pptx](docs/SkillForge_AI_Presentation.pptx)

### Demo recordings

The repository's demo assets are preserved as-is. Select a recording to view it on GitHub:

| Recording | Demo |
| --- | --- |
| SkillForge product walkthrough | [skillforgeAI.mp4](demo/skillforgeAI.mp4) |
| Mining to mining operations | [reel_01_mining_to_mining_ops.mp4](demo/reel_01_mining_to_mining_ops.mp4) |
| Mining to civil infrastructure | [reel_02_mining_to_civil_infra.mp4](demo/reel_02_mining_to_civil_infra.mp4) |
| Mining to supply chain | [reel_03_mining_to_supply_chain.mp4](demo/reel_03_mining_to_supply_chain.mp4) |
| Mining to data analytics | [reel_04_mining_to_data_analytics.mp4](demo/reel_04_mining_to_data_analytics.mp4) |
| Mining to ESG consulting | [reel_05_mining_to_esg_consulting.mp4](demo/reel_05_mining_to_esg_consulting.mp4) |
| Technical stack deep dive | [reel_06_tech_stack_deep_dive.mp4](demo/reel_06_tech_stack_deep_dive.mp4) |

## Problem Statement Coverage Matrix

| Deliverable | Implementation in SkillForge AI |
| --- | --- |
| **1. User Onboarding** | Resume upload (`.pdf`/`.docx`) + JD paste/upload (`POST /analyze`) **and** **Quick Student Profile** tab (`POST /analyze-profile` for students without a resume) |
| **2. Career Exploration** | 57 O*NET-aligned roles (`profession_mapping_engine_dataset_v7.json`), Top 3 role cards, and interactive **Track Switcher** |
| **3. Skill Assessment** | Hybrid Keyword + Semantic extraction, calendar-union FTE experience estimation, and **Skill Inspector Drawer** verification |
| **4. AI Skill Gap Analysis** | Deterministic Module 4 (`direct_gap_score` & `adjusted_gap_score`) + Module 8 explainability traces |
| **5. Personalised Roadmap & Weekly Timeline** | Interactive `@xyflow/react` + `elkjs` layered DAG, exact **PCKP MILP** time-budget solver (`POST /reoptimize`), and **Week-by-Week Schedule Table** |
| **6. Practical Project Recommendations** | Curated 36-project **Portfolio Project Recommender** (`module7/projects.json`, `module7/project_recommender.py`) matched to gap skills and target role |
| **7. Persistent Progress Tracking** | `localStorage`-backed **Progress Tracker Bar** (% complete, completed skills & projects, hours remaining, checklist state) |
| **8. Interview & Opportunity Prep** | **Gap-Targeted Interview Prep Panel** (practice questions, difficulty tags, answer tips, and prep checklist) |

## AI Models, Algorithms & Third-Party Tools Disclosure

| Component | Model / Algorithm / Library | Role & Transparency |
| --- | --- | --- |
| **Semantic Skill Matching** | `sentence-transformers/all-MiniLM-L6-v2` (PyTorch CPU) + `.npz` cache | Local 384-d embeddings over 1,564 canonical skills (1,575 taxonomy entries) |
| **Dependency Graph & Scheduling** | `NetworkX` DAG + `scipy.optimize.milp` (HiGHS PCKP solver) | Deterministic topological phasing and exact study-budget optimization |
| **Executive Advisor (Local-First)** | Deterministic Heuristic Engine (default `AI_ADVISOR_PROVIDER=local`) | Zero external calls by default; optional `google-genai` (`gemini-3.5-flash-lite`) with **EU AI Act Art. 50** provenance & strict PII isolation |
| **Document Parsing** | `pypdf` + `pdfplumber` + `python-docx` | MIT/BSD parsing with `iter_inner_content()`, DrawingML text boxes, and Zip-Slip/ZIP-bomb guards |
| **Web Stack** | `FastAPI`, `React 19`, `Vite`, `@xyflow/react`, `elkjs` | Interactive layered DAG, offline Vercel Demo Mode, and REST API |

## Quick Setup (Local, Docker, GHCR & Vercel Demo)

- **Pre-built Container (GitHub Container Registry):**
  ```bash
  docker pull ghcr.io/kirat11x/skillforge-ai---ai-adaptive-onboarding-engine:latest
  docker run -p 8080:8080 -e PORT=8080 ghcr.io/kirat11x/skillforge-ai---ai-adaptive-onboarding-engine:latest
  ```
- **Local Dev:**
  ```bash
  .venv/bin/python run_system.py   # Backend http://127.0.0.1:8000 | Frontend http://127.0.0.1:5173
  ```
- **Docker Compose:**
  ```bash
  docker compose up --build        # Full stack at http://localhost:8080
  ```
- **Vercel Static Demo Deploy:**
  Import `Website/frontend` in Vercel (`npm run build` → `dist/`). Pre-computed real pipeline snapshots (`src/data/demoSnapshots.js`) + client-side PCKP fallback work with zero backend required, or set `VITE_API_URL` to a Cloud Run (`Dockerfile.cloudrun`) backend.

## Problem
Traditional onboarding is static: the same learning track is assigned to everyone, which wastes time for strong candidates and overwhelms beginners.

The system implements a multi-stage, capability-aware intelligence pipeline:

```mermaid
flowchart TD
	A([Resume]) --> B[Skill Extraction]
	B --> C[Strength Scoring]
	JD([Job Description]) --> D[Requirement Extraction]
	D --> E[Requirement Weighting]

    %% Core Processing
    C --> F[Aligned Profiles List Generator]
    C --> G{Gap Analysis}
    E --> G

    %% Output Stages
    G --> H[Upskilling Roadmap]
    H --> I[Reasoning & Logic Layer]
    I --> J([Output Display])
```
## Why This Matters

- Eliminates redundant training for experienced hires
- Prevents skill gaps for beginners through structured progression
- Enables explainable decision-making in AI-driven onboarding
- Bridges the gap between hiring signals and real competency development

## Core Capabilities Implemented

1. Resume parse extraction (robust PDF parsing + sectioning)
2. Resume skill extraction via keyword + semantic layers
3. JD parse extraction
4. JD skill extraction and requirement weighting (keyword + semantic)
5. Gap extraction between candidate and role requirements
6. Profession mapping based on skillset extracted from resume
7. Roadmap generation via dependency-aware inference over skill mastery graphs and current capability state
8. Curated and attached relevant learning resources for each identified skill gap

`Each stage produces deterministic, structured JSON outputs enabling traceability and explainable decision-making.`

## Key Innovation

Unlike traditional resume parsers, this system:
- Understands skill relationships via dependency graphs
- Adapts learning paths dynamically based on current capability
- Provides full explainability for every recommendation
- Separates skill understanding (profession mapping) from gap evaluation to ensure context-aware recommendations

## End-to-End Pipeline
```text
Resume PDF + JD PDF
	-> Module 1: Resume Parse Extraction
	-> Module 2: Resume Keyword + Semantic Skill Engine
	-> Module 3: JD Parse + JD Keyword/Semantic + Requirement Scoring
	-> Module 4: Gap Extraction (Resume vs JD)
	-> Module 5: Profession Mapping Engine (O*NET Alignment)
	-> Module 6: Adaptive Path Engine (NetworkX Dependency Graph)
	-> Module 7: Learning Resource Layer (Curated Roadmap)
	-> Module 8: Final Learning Roadmap (Provide explanable results in text format)
	-> JSON outputs for explainable decisioning and UI
	-> Output on User Terminal
```
## Architecture
```mermaid
flowchart LR
    %% Inputs
    A[Resume PDF] --> B[Module 1 Resume Parser]
    J[Job Description PDF/Text] --> K[Module 3 JD Parser]

    %% Resume Branch
    B --> C[Module 2A Resume Keyword Extractor]
    B --> D[Module 2B Resume Semantic Extractor]
    C --> E[Module 2 Resume Combine + Strength Score]
    D --> E

    %% JD Branch
    K --> L[Module 3 Keyword Extractor]
    K --> M[Module 3 Semantic Extractor]
    L --> N[Module 3 JD Combine + Requirement Weight]
    M --> N

    %% Core Processing & Mapping
    E --> O[Module 4 Gap Engine]
    N --> O
    E --> P[Module 5 Profession Mapping Engine]

    %% Learning Path & Resources
    O --> Q[Module 6 Adaptive Path Engine]
    P --> Q
    Q --> R[Module 7 Learning Resource Layer]
    R --> S([Module 8 Final Learning Roadmap])
```

## Module Breakdown & OOD Architecture

All 8 pipeline stages live in [`pipeline/skillforge Ai/skillforge Ai/`](pipeline/skillforge%20Ai/skillforge%20Ai/) and execute in memory through [`SkillForgePipeline`](pipeline/skillforge%20Ai/skillforge%20Ai/inprocess_pipeline.py) (`inprocess_pipeline.py`), backed by shared OOD components in [`shared/`](pipeline/skillforge%20Ai/skillforge%20Ai/shared/):

- `shared/taxonomy.py` (`SkillTaxonomy`): Single source of truth for the canonical 1,564-skill inventory, aliases, and patterns (`skill_taxonomy_500plus(1).json`).
- `shared/doc_parser.py` (`SectionedDocumentParser`): Shared PDF/DOCX extraction base class with `pypdf`, `pdfplumber`, and `python-docx` support.
- `shared/semantic_pipeline.py` (`SemanticPipeline`) & `shared/fusion.py` (`SkillSignalFusion`): Unified semantic matching + keyword fusion reused across both Resume and JD flows.
- `shared/resource_catalog.py` (`ResourceCatalog`): Shared alias normalization, placeholder filtering, fallback buckets, and resource curation across Modules 6 and 7.
- `shared/prerequisites.py` & `shared/utils.py`: Implied prerequisite inference and shared numeric/regex helpers.

### Module 1: Document Intake + Parse Extraction
Path: `module_1_Parse_extractor/main_extraction.py` (`ResumeParser(SectionedDocumentParser)`)

Input:
- Resume PDF

Core approach:
- Uses `pypdf` + `pdfplumber` (and `python-docx` with `iter_inner_content()` + DrawingML text box extraction)
- Heading-aware section splitting (`skills`, `projects`, `experience`, `education`, etc.)
- Hyperlink extraction and table extraction

Output JSON shape (conceptual):
```json
{
	"raw_text": "...",
	"sections": {
		"skills": ["..."],
		"projects": ["..."],
		"experience": ["..."],
		"education": ["..."]
	},
	"hyperlinks": ["https://..."],
	"tables": []
}
```

Pipeline output location:
- `output/resume/module_1/<resume_name>.txt`

### Module 2: Resume Skill Engine (Keyword + Semantic)

#### Module 2A: Keyword Extraction
Path: `module2/module2_Keyword/lay1.py` (`LayerAExtractor`)

Core approach:
- `SkillTaxonomy`-driven exact/alias skill matching with configurable alias precedence (`build_term_index`)
- Section-aware context tracking and evidence snippet extraction
- Mention counting and confidence score

Output file:
- `output/resume/module_2/A/layer_a_keywords.json`

Output JSON shape (conceptual):
```json
{
	"python": {
		"confidence": 1.0,
		"source": ["keyword"],
		"mentions": 3,
		"contexts": ["skills", "project"],
		"category": "hard_skill",
		"taxonomy_category": "Programming",
		"sub_category": "Language"
	},
	"__meta__": {
		"skills_count": 120
	}
}
```

#### Module 2B: Semantic Extraction
Paths: `shared/semantic_pipeline.py` (`SemanticPipeline`) + compatibility shims in `module2/module2_semantic/` (`generate_resume_skill_json.py`, `personB_pipeline.py`, `fusion.py`)

Core approach:
- Embeddings with `SentenceTransformer(all-MiniLM-L6-v2)` over cached `.npz` skill matrices
- Detects semantic equivalence where exact keywords are missing
- Fuses keyword evidence + semantic signals via `SkillSignalFusion`

Output file:
- `output/resume/module_2/B/layer_a_semantic_resume.json`

Why this matters:
- Example: "built image recognition pipeline" can map toward "computer vision" even if exact phrase is absent.

#### Module 2C : Fusion & Experience Strength Engine
Path: `module2/combine.py` (`SkillScoreCombiner`)

Formula implemented:
- `SkillScore = SectionWeight + FrequencyWeight + ContextWeight (+ EducationScore)`
- Confidence fusion: `0.6 * keyword_confidence + 0.4 * semantic_confidence`

Output file:
- `output/resume/module_2/Module_2_combined.json`

Output JSON includes:
- `resulting_score` (0-10)
- `strength_breakdown`
- confidence + source trace

### Module 3: JD Requirement Intelligence

#### JD Parse Extraction
Paths:
- `module_3_jd/main_extraction.py` (`JobDescriptionParser(SectionedDocumentParser)`)
- `module_3_jd/run_jd_parser.py`

Extracts structured JD sections such as:
- `required_skills`, `preferred_skills`, `qualifications`, `experience`, `education`, etc.

Outputs:
- `output/jd/module_3/jd_resulting_text.txt`
- `output/jd/module_3/jd_parsed_output.json`

#### JD Keyword + Semantic + Weighted Scoring
Path: `module_3_jd/jd_req/run_jd_scoring_pipeline.py` (`JDRequirementScorer`)

Core approach:
- Reuses canonical `LayerAExtractor` (`override_aliases=True, include_patterns=False`) and `SemanticPipeline` on JD text (eliminating duplicate JD extractors)
- Detects priority language like: `mandatory`, `must have`, `required`, `preferred`, `good to have`, plus boilerplate-filtered experience years
- Produces requirement weights with phrase and context signals

Outputs:
- `output/jd/module_3/module2_Keyword/layer_a_keywords.json`
- `output/jd/module_3/module2_semantic/layer_a_semantic_resume.json`
- `output/jd/module_3/COMBINED/layer_a_combined_scored.json`

### Module 4: Gap Extraction Engine
Path: `module4/gapengine.py` (`GapAnalyzer`)

Inputs:
- Resume combined skill JSON
- JD combined weighted JSON

Core logic:
- Compares normalized resume score vs. JD score per skill
- Applies dynamic candidate-vs-JD level normalization and OR-clause satisfaction (`"Python, Bash, or Go"`)
- Produces non-negative deficit magnitudes (`gap_score`), surplus, classification, and action priority

Gap output file:
- `output/module_4/gapengine_output.json`

`Gap score is computed as max(0, adjusted_jd_score − resume_score), where higher positive values indicate stronger skill gaps and higher priority for upskilling.`

Output JSON shape (conceptual):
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
		"category": "hard_skill",
		"taxonomy_category": "Cloud"
	}
}
```

### Module 5: Profession Mapping Engine
Path: `module5/profession_mapper.py` (`ProfessionMapper`)

Inputs:
- Resume combined skill scores

Core approach:
- Uses O*NET-inspired profession dataset (`profession_mapping_engine_dataset_v7.json`, 57 roles)
- Matches resume skill vector against profession role vectors
- Uses cosine similarity with role priors, level bias, generic-skill caps, and core overlap signals to predict best-fit roles

Output file:
- `output/module_5/profession_mapping_output.json`

Output JSON includes top-matching professions with similarity scores and skill matches/gaps.

### Module 6: Adaptive Path Engine & PCKP Time-Budget Optimizer
Paths: `module6/graph_info.py` (`GraphEngine`), `module6/pckp_optimizer.py` (`PCKPOptimizer`), `module6/graph_browser.py`

Inputs:
- Gap JSON (Module 4 output)
- Profession mapping (Module 5 output)
- Skill dependency graph and dataset

Core approach:
- Constructs separate Target JD and Profession directed skill dependency DAGs and performs prerequisite-aware topological ordering (`Phase 1..N`)
- Computes priority formula: `Priority = (EffectiveGap × EffectiveImportance × DependencyWeight) / (Difficulty + 0.1)`
- Solves exact Precedence-Constrained Knapsack Optimization (PCKP via `scipy.optimize.milp`) over study-hour budgets
- Ensures prerequisites are taught before dependent skills

Output files:
- `output/module_6/adaptive_path_output.json`
- `output/module_6/Graphs/` (optional HTML graph exports in CLI runs)

### Module 7: Learning Resource & Portfolio Project Layer
Paths: `module7/resource_layer.py` (`LearningResourceLayer`), `module7/project_recommender.py` (`ProjectRecommender`)

Inputs:
- Adaptive path output (Module 6)
- Curated static resource catalog (`module7/resources.json`, 1,717 skill bundles / 3,531 entries) & portfolio catalog (`module7/projects.json`, 36 projects)

Core approach:
- Composes `ResourceCatalog` to attach 2–3 verified, placeholder-filtered resources per skill in priority order (`module7 static JSON → module5 dataset → categorical fallbacks`)
- Matches up to 4 hands-on portfolio projects to close remaining gap skills and reinforce target role readiness

Output file:
- `output/module_7/learning_resources_output.json`

### Module 8: Final Reasoning & Explainability Engine
Path: `module8/reasoning_engine.py` (`ReasoningEngine`)

Inputs:
- Module 4 gap output (`output/module_4/gapengine_output.json`)
- Module 5 profession mapping output (`output/module_5/profession_mapping_output.json`)
- Module 6 adaptive roadmap output (`output/module_6/adaptive_path_output.json`)

Core approach:
- Synthesizes signals from gap severity, JD importance, profession-fit, and dependency-aware roadmap priority
- Produces an explainable reasoning trace for:
	- JD qualification judgement (`matched`, `qualified`, `not_qualified`)
	- Why specific roadmap skills were prioritized first
	- Why certain professions were selected as best-fit
	- Why critical/moderate gaps were marked
	- Why some skills were deferred in the current roadmap
- Builds both machine-readable JSON reasoning and human-readable text report

Output files:
- `output/module_8/reasoning_trace_output.json`
- `output/module_8/reasoning_trace.txt`

Key output sections (JSON):
- `jd_qualification_assessment`
- `decision_perspective`
- `all_jd_gaps_with_priority`
- `roadmap_reasoning`
- `profession_reasoning`
- `gap_reasoning`
- `contrast_reasoning`
- `report_text`

Output JSON shape (conceptual):
```json
{
	"summary_line": "Every recommendation ... explainable",
	"jd_qualification_assessment": {
		"verdict": "qualified",
		"coverage_ratio": 0.67,
		"summary": "Overall JD judgement: Qualified ...",
		"reasoning_trace": ["..."]
	},
	"decision_perspective": {
		"best_fit_role": "Backend Engineer",
		"target_jd_role": "System Software Engineer",
		"roadmap_policy": "JD alignment first, role support second."
	},
	"all_jd_gaps_with_priority": [
		{
			"rank": 1,
			"skill": "sql",
			"gap_level": "Critical Gap",
			"gap_score": 4.8
		}
	],
	"roadmap_reasoning": [
		{
			"skill": "sql",
			"heading": "SQL selected first because:",
			"reasoning_trace": ["..."]
		}
	],
	"report_text": "Reasoning Trace ..."
}
```

CLI options (optional):
- `--top-k` controls how many top items are included per reasoning section (default: 3)
- `--text-out` controls the rendered text report output path


## Run The Full Pipeline
From the repository root:

```bash
.venv/bin/python pipeline/run_pipeline.py
```

Default pipeline inputs in `pipeline/run_pipeline.py`:
- Resume: `pipeline/main_Resume-2.pdf`
- JD: `pipeline/System Software Engineer.pdf`
- Output directory: `pipeline/output/` (override with `--output-dir`; runtime outputs are gitignored)

Main generated outputs inside `--output-dir`:
- `resume/module_1/*.txt`
- `resume/module_2/A/layer_a_keywords.json`
- `resume/module_2/B/layer_a_semantic_resume.json`
- `resume/module_2/Module_2_combined.json`
- `jd/module_3/jd_parsed_output.json`
- `jd/module_3/COMBINED/layer_a_combined_scored.json`
- `module_4/gapengine_output.json`
- `module_5/profession_mapping_output.json`
- `module_6/{adaptive_path_output.json,roadmap_jd.json,roadmap_profession.json,Graphs/*.html}`
- `module_7/learning_resources_output.json`
- `module_8/{reasoning_trace_output.json,reasoning_trace.txt}`


## Suggested Local Setup
Python 3.10+ (3.11 tested) is recommended.

Install dependencies:
```bash
pip install -r "pipeline/skillforge Ai/skillforge Ai/requirements.txt"
pip install -r Website/backend/requirements.txt
pip install -r requirements-dev.txt
```

Notes:
- Semantic modules auto-select CPU/CUDA and cache canonical embeddings in `.npz`.
- If `sentence-transformers` is unavailable, semantic matching falls back gracefully to keyword scores.

## Website & Web Interface

The SkillForge project includes a full-stack web application that exposes the 8-module AI pipeline over FastAPI and renders interactive roadmaps, gap analytics, and career advisory plans in React.

### Architecture Overview

```text
Website/
├── backend/                        → FastAPI REST API server
│   ├── main.py                     → App entrypoint, CORS, security headers, SlidingWindowRateLimiter
│   ├── routes/
│   │   ├── analyze.py              → POST /analyze multipart PDF/DOCX upload endpoint
│   │   ├── profile.py              → POST /analyze-profile (StudentProfileSynthesizer)
│   │   └── reoptimize.py           → POST /reoptimize (RoadmapReoptimizerService / PCKP solver)
│   ├── services/
│   │   ├── pipeline_service.py     → SkillForgeAnalysisService orchestrating inprocess_pipeline
│   │   └── gemini_service.py       → CareerAdvisorService (local heuristic + optional Gemini)
│   ├── utils/
│   │   ├── parser.py               → DashboardResponseBuilder, WeeklyTimelineBuilder, InterviewPrepGenerator
│   │   └── validation.py           → UploadValidator (magic-byte, Zip-Slip, ZIP-bomb guards)
│   └── requirements.txt
└── frontend/                       → React 19 + Vite SPA
    ├── src/
    │   ├── pages/                  → ResumeAnalyzerPage.jsx
    │   ├── components/             → UploadCard, ResultsDashboard, AICareerAdvisorCard, SkillTable,
    │   │                             RoleMatchSection, RoadmapDag, SkillInspectorDrawer, WeeklyTimelineTable,
    │   │                             ProjectRecommendations, InterviewPrepPanel, ReasoningTracePanel, ProgressTrackerBar
    │   ├── utils/                  → apiClient.js (SkillForgeApiClient), formatting.js, clientReoptimizer.js
    │   ├── data/                   → demoSnapshots.js (instant offline Demo Mode)
    │   └── styles/                 → app.css
    ├── package.json                → Dependencies & scripts
    └── vite.config.js              → Proxy /api -> http://127.0.0.1:8000
```

### Backend Setup (FastAPI API Server)

Path: `Website/backend/`

**Install dependencies:**
```bash
pip install -r Website/backend/requirements.txt
```

**Key features:**
- CORS middleware, security response headers (`X-Request-ID`, `nosniff`, `DENY`), and `SlidingWindowRateLimiter` on `POST /analyze`
- Strict upload hardening (`UploadValidator` checking `.pdf` magic bytes, `.docx` Zip-Slip paths, uncompressed size, and compression ratio)
- Unified response shaping via `SkillForgeAnalysisService` & `DashboardResponseBuilder`

**API Endpoints:**

| Endpoint | Method | Purpose | Input |
|----------|--------|---------|-------|
| `/health` | GET | Check API server status | None |
| `/analyze` | POST | Analyze resume and optionally compare with JD | Multipart: `file` (PDF/DOCX), optional `job_description` or `job_description_text`, `infer_prerequisites`, `excluded_prerequisites` |
| `/analyze-profile` | POST | Synthesize roadmap for students without a resume | JSON (`ProfileAnalyzeRequest`: education, interests, skills, target role, study schedule) |
| `/reoptimize` | POST | Solve PCKP time-budget roadmap slice dynamically | JSON (`ReoptimizeRequest`: roadmapItems, edges, budgetHours, completedSkills, excludedPrerequisites) |

**Running the backend:**
From the repository root (required for package resolution `Website/backend`):
```bash
uvicorn backend.main:app --app-dir Website --reload --host 0.0.0.0 --port 8000
```

Or launch both backend and frontend together with a single command:
```bash
.venv/bin/python run_system.py
```

The API will be available at `http://localhost:8000` with interactive docs at `http://localhost:8000/docs`.

### Frontend Setup (React + Vite)

Path: `Website/frontend/`

**Install dependencies & run dev server:**
```bash
cd Website/frontend
npm install
npm run dev     # http://localhost:5173 (proxies /api -> http://127.0.0.1:8000)
```

**Available scripts:**
- `npm run dev` - Start development server with hot reload
- `npm run lint` - Run ESLint checks
- `npm run build` - Build optimized production bundle (`dist/`)
- `npm run preview` - Preview production build locally

### Workflow

1. User uploads a resume (`.pdf`/`.docx`) with an optional JD, fills in the **Quick Student Profile**, or selects an instant **Demo Mode** snapshot (`?demo=sample-gto-intern`).
2. `SkillForgeApiClient` calls `/analyze` or `/analyze-profile`, executing `SkillForgePipeline` (Modules 1–8) in memory.
3. `DashboardResponseBuilder` returns structured overview metrics, skill gaps, roles, DAG nodes/edges, weekly timeline, projects, interview prep, advisor brief, and Module 8 reasoning traces.
4. Frontend renders:
   - AI Career Advisor Executive Brief & verified prerequisite toggles
   - Resume vs. JD Gap Status comparison bar, Best-Fit Role cards, and expandable Hard/Soft Skill tables
   - Interactive layered `@xyflow/react` + `elkjs` Roadmap DAG + live **PCKP Study Budget slider** (`POST /reoptimize`)
   - Skill Inspector Drawer, Week-by-Week Schedule, Practical Portfolio Projects, Interview Prep Panel, and Progress Tracker Bar (`localStorage`)

### Production Build

To build for production:

```bash
# Build frontend
cd Website/frontend
npm run build

# Output goes to dist/ for static hosting
```

The backend can be deployed with standard ASGI/WSGI servers (Gunicorn, Waitress, etc.).

## Evaluation:
- Validated skill extraction consistency across varied resume formats (structured vs unstructured PDFs)
- Verified semantic mapping correctness for indirect skill mentions (e.g., project descriptions → domain skills)
- Tested gap prioritization against manually curated role requirements for alignment

## Characteristics of this Project:
This project presents an AI-driven, adaptive onboarding engine that transforms static, one-size-fits-all training into personalized, role-specific learning pathways through structured skill analysis and explainable reasoning:

1. **Technical depth**: dual-layer extraction (keyword + semantic), weighted scoring, NetworkX graph reasoning, cosine similarity matching
2. **Product clarity**: deterministic JSON contracts at each stage, modular outputs from Resume→Gap→Profession→Path→Resources
3. **Explainability**: confidence scores, skill dependencies, reasoning per recommendation, priority formulas visible in output
4. **Reliability**: robust parser, fallback extraction, static resource catalogs (no hallucination)
5. **Originality**: skill dependency graph, adaptive priority weighting, profession mapping before role-specific gaps

## Design Principles:
- **Deterministic over generative**: avoids hallucination by relying on structured pipelines instead of free-form LLM outputs
- **Modular architecture**: each stage operates independently via strict JSON contracts
- **Explainability-first**: every recommendation is traceable to underlying scores and dependencies
- **Resource efficiency**: designed to run on CPU-only environments without requiring large-scale infrastructure

## Current Implementation Status

- In-process 8-module OOD orchestrator (`SkillForgePipeline` in `inprocess_pipeline.py`) with singleton `all-MiniLM-L6-v2` + `.npz` cache over 1,564 canonical skills (1,575 taxonomy entries, ~1.4s per request)
- Shared pipeline layer (`shared/`): `SkillTaxonomy`, `SectionedDocumentParser`, `SemanticPipeline`, `SkillSignalFusion`, `ResourceCatalog`, `prerequisites.py`, and `utils.py`
- Module 1: `ResumeParser` (`pypdf` + `pdfplumber` + `python-docx` with Zip-Slip/ZIP-bomb upload hardening)
- Module 2: Resume skill extraction (`LayerAExtractor` keyword + `SemanticPipeline` semantic + `SkillScoreCombiner` with calendar-union FTE experience estimation)
- Module 3: `JobDescriptionParser` + `JDRequirementScorer` non-saturating requirement weighting (mandatory/required/preferred + local years)
- Module 4: `GapAnalyzer` (`direct_gap_score` & `adjusted_gap_score`, resume vs. JD comparison with OR-clause satisfaction)
- Module 5: `ProfessionMapper` (O*NET-inspired cosine similarity across 57 roles)
- Module 6: `GraphEngine` skill dependency DAG + `PCKPOptimizer` exact time-budget MILP solver (`scipy.optimize.milp` via `POST /reoptimize`)
- Module 7: `LearningResourceLayer` (1,717 skill bundles / 3,531 curated entries with verified `https://` URLs) + `ProjectRecommender` (36 curated portfolio projects)
- Module 8: `ReasoningEngine` + local-first `CareerAdvisorService` (`AI_ADVISOR_PROVIDER=local` default, optional `google-genai` `gemini-3.5-flash-lite` with EU AI Act Art. 50 provenance)
- Frontend: React 19 + Vite interactive layered DAG (`@xyflow/react` + `elkjs`), `SkillTable`, `RoleMatchSection`, `SkillInspectorDrawer`, Track Switcher, Study Budget slider, Weekly Schedule, Portfolio Projects, Interview Prep, and offline Demo Mode
- Deployment & Tests: `Dockerfile.cloudrun` (Google Cloud Run), `Dockerfile.space` (HF Spaces), `docker-compose.yml`, `HOSTING.md`, CI workflow, and 44-test `pytest` suite + ESLint/Vite production build

## Known Limitations:

- Semantic extraction quality depends on embedding model generalization
- Domain-specific or niche skills may not be fully captured in taxonomy
- JD parsing accuracy varies with highly unstructured or vague job descriptions

## Possible Extensions

- Can extend skill analysis from just Resume to analyzing the provided Proof-of-Work Docs and Pages
- Job Profile details can be enhanced by inferring patterns from previous hires
- These details can be further coupled with candidates' performance across various profiles for their better insights
