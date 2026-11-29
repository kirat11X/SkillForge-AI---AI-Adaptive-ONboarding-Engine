#!/usr/bin/env bash
# Assemble the files a Hugging Face Space needs into a directory (a clone of your Space repo, or a new folder):
#   hf-space/stage.sh path/to/space-clone
# Copies from the working tree, so it also picks up the vendored "pipeline/skillforge Ai/skillforge Ai" source.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${1:?usage: hf-space/stage.sh <destination-dir>}"
mkdir -p "$DEST"
DEST="$(cd "$DEST" && pwd)"

[ -f "$ROOT/pipeline/skillforge Ai/skillforge Ai/requirements.txt" ] || {
  echo "pipeline/skillforge Ai/skillforge Ai is empty - copy the module source in first (see HOSTING.md)." >&2
  exit 1
}

cp "$ROOT/Dockerfile.space" "$DEST/Dockerfile"
cp "$ROOT/hf-space/README.md" "$DEST/README.md"
(cd "$ROOT" && tar -c \
  --exclude='__pycache__' --exclude='*.pyc' \
  --exclude='Website/backend/uploads/*' --exclude='pipeline/output' \
  Website/backend pipeline) | tar -x -C "$DEST"

echo "Staged Space files in $DEST"
