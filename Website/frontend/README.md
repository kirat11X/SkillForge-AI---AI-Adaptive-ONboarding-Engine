# SkillForge AI Frontend

React 19 + Vite UI for the SkillForge AI Adaptive Onboarding Engine.

## Features

- **Resume & JD Upload (`UploadCard.jsx`)**: Upload `.pdf` / `.docx` resumes and optional `.pdf` / `.docx` or pasted job descriptions, with toggleable implied-prerequisite inference.
- **Interactive Layered DAG (`RoadmapDag.jsx`)**: Left-to-right Phase 1 → Phase N dependency graph computed with `elkjs` and rendered with `@xyflow/react`.
- **Track Switcher & Time-Budget Optimizer (`ResultsDashboard.jsx`)**: Switch between the Target JD Roadmap and Top 3 Mapped Professions, adjust the Study Budget slider (`10h–120h`), and mark skills as known to re-solve the phased roadmap in real time via `POST /reoptimize`.
- **Skill Inspector Drawer (`SkillInspectorDrawer.jsx`)**: Click any DAG node or Skill Table row to inspect resume evidence snippets, Direct vs. Growth-Adjusted gap scores, Module 8 reasoning, and Module 7 learning resources.
- **AI Career Advisor Provenance**: Displays local heuristic vs. Gemini provenance (`provenance`, `modelUsed`, `advisoryNotice`).

## Scripts

```bash
npm install
npm run dev     # starts Vite dev server with /api proxy -> http://127.0.0.1:8000
npm run lint    # ESLint check
npm run build   # production bundle -> dist/
```

Set `VITE_API_URL` (see `.env.example`) when deploying to Vercel against a remote Cloud Run / HF Space backend.
