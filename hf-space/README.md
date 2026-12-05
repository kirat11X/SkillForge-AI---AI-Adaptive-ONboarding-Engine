---
title: SkillForge AI API
emoji: 🛠️
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

FastAPI backend for SkillForge AI (resume vs. job-description gap analysis, student profile onboarding, and interactive roadmap optimization).

- `GET /health` → `{"status": "ok"}`
- `POST /analyze` (multipart: `file` = resume PDF/DOCX, optional `job_description` PDF/DOCX or `job_description_text`)
- `POST /analyze-profile` (JSON onboarding profile for students without a resume PDF)
- `POST /reoptimize` (JSON exact PCKP time-budget roadmap re-optimization)

The UI is deployed separately as a static site (Vercel). Set the Space variable `ALLOWED_ORIGINS` to its URL.
