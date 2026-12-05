# Hosting SkillForge

The UI is a static React build deployed on **Vercel**. The backend (FastAPI + the 8-module in-process pipeline + `all-MiniLM-L6-v2` + `.npz` taxonomy store) runs as a container on **Google Cloud Run** (recommended zero-cost tier) or **Hugging Face Spaces** (note: new HF Docker Spaces now require **HF PRO ($9/mo)**).

```
browser ──► Vercel (static UI, VITE_API_URL baked in at build time)
   │
   └──────► https://<service>-<hash>.a.run.app  (POST /analyze, POST /analyze-profile, POST /reoptimize, GET /health)
```

Local development is unchanged: `python run_system.py` and `docker compose up --build` use the `/api` proxy (the UI only talks to a remote backend when `VITE_API_URL` is set).

---

## 1. Backend → Google Cloud Run (Recommended Free Tier)

Google Cloud Run's always-free monthly tier includes **180,000 vCPU-seconds**, **360,000 GiB-seconds**, and **2 million requests/month**. `Dockerfile.cloudrun` pre-bakes `all-MiniLM-L6-v2` and the `.npz` taxonomy matrix at build time (`HF_HUB_OFFLINE=1`), honors `$PORT` (`8080`), and runs as non-root `appuser`.

1. Authenticate and set your project:

   ```bash
   gcloud auth login
   gcloud config set project <YOUR_GCP_PROJECT_ID>
   gcloud services enable run.googleapis.com cloudbuild.googleapis.com
   ```

2. Build and deploy from the repo root (2 vCPU / 2 GiB recommended for fast CPU inference):

   ```bash
   gcloud builds submit --tag gcr.io/<YOUR_GCP_PROJECT_ID>/skillforge-api -f Dockerfile.cloudrun .
   gcloud run deploy skillforge-api \
     --image gcr.io/<YOUR_GCP_PROJECT_ID>/skillforge-api \
     --platform managed \
     --region us-central1 \
     --allow-unauthenticated \
     --cpu 2 \
     --memory 2Gi \
     --port 8080 \
     --set-env-vars "ENV=production,ALLOWED_ORIGINS=https://<your-project>.vercel.app,AI_ADVISOR_PROVIDER=local"
   ```

3. Verify the deployed service:

   ```bash
   curl https://<YOUR_CLOUD_RUN_URL>/health   # {"status":"ok"}
   ```

Test `Dockerfile.cloudrun` locally before deploying:

```bash
docker build -f Dockerfile.cloudrun -t skillforge-cloudrun .
docker run --rm -p 8080:8080 skillforge-cloudrun
```

---

## 2. Alternative: Hugging Face Spaces (Requires HF PRO)

> **Note:** Creating new Docker Spaces on Hugging Face now requires an **HF PRO ($9/mo)** subscription. If you already have an existing free Space or an HF PRO account:

```bash
hf-space/stage.sh /tmp/skillforge-space
hf upload <HF_USER>/<SPACE_NAME> /tmp/skillforge-space . --repo-type=space
```

Test locally: `docker build -f Dockerfile.space -t skillforge-space . && docker run --rm -p 7860:7860 skillforge-space`.

---

## 3. UI → Vercel (Trial Demo & Production)

Deploy the React/Vite web interface to Vercel for free global edge CDN delivery and instant demo access.

### Quick Setup

1. Go to <https://vercel.com/new> and import your GitHub repository.
2. In the **Configure Project** screen:
   * **Root Directory:** Click **Edit** and select `Website/frontend` (or leave as `./` if using the repository root `vercel.json`).
   * **Framework Preset:** Select **Vite** (do **NOT** select FastAPI).
3. **Environment Variables:**
   * `VITE_API_URL` = `https://<YOUR_CLOUD_RUN_URL>` (or `https://<HF_USER>-<SPACE_NAME>.hf.space` if using Hugging Face).
4. Click **Deploy**.

> **Note on Vite environment variables:** `VITE_*` environment variables are baked into the static bundle during build time. If you update or add `VITE_API_URL` later, trigger a redeployment for the changes to take effect.

---

### Troubleshooting: `Build Failed: No FastAPI entrypoint found`

If your Vercel deployment fails with the error:
```text
Build Failed
No FastAPI entrypoint found. Set "tool.vercel.entrypoint" in pyproject.toml or define an entrypoint in one of: app.py, index.py, server.py, main.py, wsgi.py, asgi.py...
```

#### Why this happens
This repository is a monorepo containing both the Python backend and the React frontend. When Vercel imports the root directory without framework specification, its automatic detector discovers Python files and mistakenly selects the **FastAPI Serverless Framework** preset instead of building the static Vite UI.

#### How to fix it

**Method A: Update Vercel Project Settings (Recommended)**
1. In your Vercel Dashboard, navigate to your project $\rightarrow$ **Settings** $\rightarrow$ **General**.
2. Scroll to **Root Directory**, click **Edit**, enter `Website/frontend`, and click **Save**.
3. Under **Build & Development Settings**:
   * Set **Framework Preset** to **Vite**.
   * Build Command: `npm run build`
   * Output Directory: `dist`
   * Install Command: `npm ci`
4. Go to the **Deployments** tab, select the latest deployment, click the three dots (`...`), and select **Redeploy**.

**Method B: Zero-Config Root Deployment (`vercel.json`)**
The repository includes a root-level `vercel.json` that instructs Vercel to route builds into `Website/frontend` even if you leave the Root Directory set to `./`:
```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "framework": "vite",
  "installCommand": "cd Website/frontend && npm ci",
  "buildCommand": "cd Website/frontend && npm run build",
  "outputDirectory": "Website/frontend/dist",
  "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }]
}
```

---

### Running the Vercel Trial Demo

1. Once the frontend is deployed on Vercel (`https://<your-project>.vercel.app`), users can immediately access the full interactive interface:
   * Drag-and-drop resume uploading (`.pdf`/`.docx`) and Quick Student Profile onboarding (`POST /analyze-profile`)
   * Custom or built-in Job Description targeting and offline interactive Demo Mode
   * Resume vs. JD gap comparison bar, expandable skill tables, role-fit cards, and `@xyflow/react` + `elkjs` interactive topological DAGs with live PCKP study-budget re-optimization
   * Weekly study timeline, portfolio project recommendations, gap-targeted interview prep, and dual-mode AI Career Advisor summary (local heuristic synthesis by default, or optional Gemini)
2. **Backend Connectivity for the Demo**:
   * Ensure `VITE_API_URL` matches your deployed backend URL.
   * If the backend container is cold-booting (e.g., initial Cloud Run spin-up or free Hugging Face Space waking from sleep), the upload card displays the active progress indicator until the pipeline finishes.
   * You can test connectivity at any time via:
     ```bash
     curl -I -H "Origin: https://<your-project>.vercel.app" https://<YOUR_API_URL>/health
     ```

---

## 4. CORS & AI Advisor Env Variables

| Name | Recommended Value | Notes |
| --- | --- | --- |
| `ENV` | `production` | Logs a warning if `ALLOWED_ORIGINS=*` |
| `ALLOWED_ORIGINS` | `https://<your-project>.vercel.app` | Comma-separated, no trailing slash |
| `ALLOWED_ORIGIN_REGEX` *(optional)* | *(unset by default)* | Set only if preview URLs are needed |
| `AI_ADVISOR_PROVIDER` | `local` | Default local heuristic engine; set `gemini` + `GEMINI_API_KEY` to opt into `gemini-3.5-flash-lite` |

---

## 5. Runtime Performance

- **In-process pipeline:** Modules 1–8 execute in memory via `SkillForgePipeline` with a pre-baked `.npz` 1,564-skill canonical taxonomy store and singleton `all-MiniLM-L6-v2` (~1.4–1.7s per `/analyze` on CPU).
- **Live time-budget solver:** `POST /reoptimize` solves PCKP (`scipy.optimize.milp`) in-memory without re-running embeddings (< 50 ms typical).
- **Sample resume:** Test locally with `pipeline/main_Resume-2.pdf`.
