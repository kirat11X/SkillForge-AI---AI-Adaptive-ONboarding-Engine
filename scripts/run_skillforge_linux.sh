#!/usr/bin/env bash
set -euo pipefail

# Linux launcher for SkillForge AI using the pre-built GHCR Docker image or full Docker Compose stack.
# Usage:
#   ./scripts/run_skillforge_linux.sh           # pulls & runs GHCR backend API on http://localhost:8000
#   ./scripts/run_skillforge_linux.sh --full    # runs full frontend + backend via docker compose on http://localhost:8080

IMAGE="ghcr.io/kirat11x/skillforge-ai---ai-adaptive-onboarding-engine:latest"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: Docker is required. Install Docker Engine / Docker Desktop first."
  exit 1
fi

if [[ "${1:-}" == "--full" ]]; then
  echo "==> Starting full SkillForge AI stack (UI + API) on http://localhost:8080 ..."
  cd "${ROOT_DIR}"
  docker compose up --build
  exit 0
fi

echo "==> Pulling SkillForge AI Docker backend image from GHCR..."
docker pull "${IMAGE}"

echo "==> Starting SkillForge AI Backend API on http://0.0.0.0:8000 (accessible to local UI & LAN Capacitor APK)..."
docker run --rm -it \
  -p 8000:8080 \
  -e PORT=8080 \
  -e ALLOWED_ORIGINS="*" \
  -e AI_ADVISOR_PROVIDER="${AI_ADVISOR_PROVIDER:-local}" \
  "${IMAGE}"
