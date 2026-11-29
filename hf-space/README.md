---
title: SkillForge AI API
emoji: 🛠️
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

FastAPI backend for SkillForge AI (resume vs. job-description gap analysis).

- `GET /health` → `{"status": "ok"}`
- `POST /analyze` (multipart: `file` = resume PDF/DOCX, optional `job_description` = PDF/DOCX)

The UI is a separate static site (Vercel). Set the Space variable `ALLOWED_ORIGINS` to its URL.
