# Hosting SkillForge

The UI is a static React build deployed on **Vercel**. The backend (FastAPI + the 8-module in-process pipeline + `all-MiniLM-L6-v2` + `.npz` taxonomy store) runs as a container on **Google Cloud Run** (recommended zero-cost tier) or **Hugging Face Spaces** (note: new HF Docker Spaces now require **HF PRO ($9/mo)**).

```
browser ──► Vercel (static UI, VITE_API_URL baked in at build time)
   │
   └──────► https://<service>-<hash>.a.run.app  (POST /analyze, POST /reoptimize, GET /health)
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

## 3. UI → Vercel

1. Go to <https://vercel.com/new> and import the GitHub repo.
2. **Root Directory:** `Website/frontend` (Framework Preset: Vite; `vercel.json` sets build command, `dist` output, and SPA rewrites).
3. **Environment Variables:** `VITE_API_URL` = `https://<YOUR_CLOUD_RUN_URL>` (Production and Preview).
4. Deploy. `VITE_*` values are baked in at build time, so redeploy after changing `VITE_API_URL`.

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

- **In-process pipeline:** Modules 1–8 execute in-memory with a pre-baked `.npz` taxonomy store and singleton `all-MiniLM-L6-v2` (~1.4–1.7s per `/analyze` on CPU).
- **Live time-budget solver:** `POST /reoptimize` solves PCKP (`scipy.optimize.milp`) in-memory without re-running embeddings (< 50 ms typical).
- **Sample resume:** Test locally with `pipeline/main_Resume-2.pdf`.
