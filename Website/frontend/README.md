# SkillForge AI Frontend

React 19 + Vite UI for the SkillForge AI Adaptive Onboarding Engine.

## Features

- **Resume, JD & Student Profile Onboarding ([`UploadCard.jsx`](src/components/UploadCard.jsx), [`ResumeAnalyzerPage.jsx`](src/pages/ResumeAnalyzerPage.jsx))**: Upload `.pdf` / `.docx` resumes with optional `.pdf` / `.docx` or pasted job descriptions (`POST /analyze`), toggle implied-prerequisite inference, or use the **Quick Student Profile** workflow (`POST /analyze-profile`). Includes instant offline Demo Mode presets (e.g. `?demo=sample-gto-intern`).
- **Role Alignment & Skill Gap Breakdown ([`RoleMatchSection.jsx`](src/components/RoleMatchSection.jsx), [`SkillTable.jsx`](src/components/SkillTable.jsx))**: Resume vs. JD gap status bar, Top 3 best-fit role cards, and expandable hard/soft skill tables.
- **Interactive Layered DAG & PCKP Budget Optimizer ([`ResultsDashboard.jsx`](src/components/ResultsDashboard.jsx), [`RoadmapDag.jsx`](src/components/RoadmapDag.jsx))**: Switch between the Target JD Roadmap and Top 3 Mapped Professions, render left-to-right Phase 1 → Phase N dependency graphs with `@xyflow/react` and `elkjs`, adjust the Study Budget slider (`10h–120h`), and mark skills as known to re-solve the phased roadmap via `POST /reoptimize` (with client-side fallback in [`clientReoptimizer.js`](src/utils/clientReoptimizer.js)).
- **Weekly Schedule, Projects, Interview Prep & Reasoning ([`WeeklyTimelineTable.jsx`](src/components/WeeklyTimelineTable.jsx), [`ProjectRecommendations.jsx`](src/components/ProjectRecommendations.jsx), [`InterviewPrepPanel.jsx`](src/components/InterviewPrepPanel.jsx), [`ReasoningTracePanel.jsx`](src/components/ReasoningTracePanel.jsx))**: Actionable weekly plan, matched portfolio projects, gap-targeted practice questions/checklists, `localStorage` progress tracking ([`ProgressTrackerBar.jsx`](src/components/ProgressTrackerBar.jsx)), and Module 8 explainability traces.
- **Skill Inspector & AI Career Advisor ([`SkillInspectorDrawer.jsx`](src/components/SkillInspectorDrawer.jsx), [`AICareerAdvisorCard.jsx`](src/components/AICareerAdvisorCard.jsx))**: Click any DAG node or Skill Table row to inspect evidence snippets, Direct vs. Growth-Adjusted gap scores, reasoning, and curated resources, alongside local heuristic / Gemini provenance metadata.

## Structure

- `src/pages/`: `ResumeAnalyzerPage.jsx`
- `src/components/`: `AICareerAdvisorCard.jsx`, `BrandLogo.jsx`, `InterviewPrepPanel.jsx`, `LoadingState.jsx`, `ProgressTrackerBar.jsx`, `ProjectRecommendations.jsx`, `ReasoningTracePanel.jsx`, `ResultsDashboard.jsx`, `RoadmapDag.jsx`, `RoleMatchSection.jsx`, `SkillInspectorDrawer.jsx`, `SkillTable.jsx`, `UploadCard.jsx`, `WeeklyTimelineTable.jsx`
- `src/utils/`: `apiClient.js` (`SkillForgeApiClient`), `formatting.js`, `clientReoptimizer.js`
- `src/data/`: `demoSnapshots.js`
- `src/styles/`: `app.css`

## Scripts

```bash
npm install
npm run dev     # starts Vite dev server with /api proxy -> http://127.0.0.1:8000
npm run lint    # ESLint check
npm run build   # production bundle -> dist/
npm run preview # preview built production bundle
```

Set `VITE_API_URL` (see `.env.example`) when deploying to Vercel against a remote Cloud Run / HF Space backend.
