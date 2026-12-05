#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

# Native Android local server bootstrapper via Termux (Android does not run Docker daemon natively).
# After starting this server, open the SkillForge AI Capacitor APK and set:
#   Backend Endpoint -> http://127.0.0.1:8000

echo "==> Installing Python & build dependencies in Termux..."
pkg update -y
pkg install -y python git clang cmake ninja rust

REPO_URL="https://github.com/kirat11X/SkillForge-AI---AI-Adaptive-ONboarding-Engine.git"
TARGET_DIR="${HOME}/SkillForge-AI"

if [[ ! -d "${TARGET_DIR}" ]]; then
  git clone --depth 1 "${REPO_URL}" "${TARGET_DIR}"
fi

cd "${TARGET_DIR}"
python -m pip install --upgrade pip
pip install -r Website/backend/requirements.txt
pip install pypdf pdfplumber python-docx networkx scipy numpy pydantic fastapi uvicorn

echo "==> Starting SkillForge AI FastAPI server locally on http://127.0.0.1:8000 ..."
uvicorn backend.main:app --app-dir Website --host 127.0.0.1 --port 8000
