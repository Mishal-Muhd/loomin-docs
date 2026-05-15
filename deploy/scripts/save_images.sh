#!/usr/bin/env bash
# =============================================================================
# save_images.sh — Run on an INTERNET-CONNECTED machine to pull and export
# all Docker images needed by Loomin-Docs as .tar files for air-gapped use.
# =============================================================================
set -euo pipefail

OUTPUT_DIR="${1:-./images}"
mkdir -p "$OUTPUT_DIR"

log() { echo "[$(date '+%H:%M:%S')] $*"; }

IMAGES=(
  "ollama/ollama:latest"
  "python:3.11-slim"
  "node:20-alpine"
  "nginx:alpine"
)

log "Pulling and saving Docker images to: $OUTPUT_DIR"

for image in "${IMAGES[@]}"; do
  log "Pulling: $image"
  docker pull "$image"

  # Safe filename: replace / and : with _
  fname=$(echo "$image" | tr '/: ' '___')
  out="$OUTPUT_DIR/${fname}.tar"
  log "Saving to: $out"
  docker save "$image" -o "$out"
  log "✓ Done: $(du -sh "$out" | cut -f1)"
done

# Also save built images (run after docker compose build)
BUILT_IMAGES=(
  "loomin-docs-frontend:latest"
  "loomin-docs-backend:latest"
)
for image in "${BUILT_IMAGES[@]}"; do
  if docker image inspect "$image" &>/dev/null 2>&1; then
    fname=$(echo "$image" | tr '/: ' '___')
    out="$OUTPUT_DIR/${fname}.tar"
    log "Saving built image: $image → $out"
    docker save "$image" -o "$out"
    log "✓ Done: $(du -sh "$out" | cut -f1)"
  else
    log "WARNING: $image not found locally — run 'docker compose build' first"
  fi
done

# Export Ollama model weights from a running Ollama container
log ""
log "Exporting Ollama model weights..."
WEIGHTS_DIR="${OUTPUT_DIR}/../weights"
mkdir -p "$WEIGHTS_DIR/manifests"

if docker ps | grep -q ollama; then
  # Copy blobs
  docker cp loomin-ollama:/root/.ollama/models/blobs/. "$WEIGHTS_DIR/" 2>/dev/null || \
    log "WARNING: Could not copy blobs. Ensure Ollama container is running with models pulled."
  # Copy manifests
  docker cp loomin-ollama:/root/.ollama/models/manifests/. "$WEIGHTS_DIR/manifests/" 2>/dev/null || true
  log "✓ Weights exported to: $WEIGHTS_DIR"
else
  log "WARNING: Ollama container not running. Start it and pull models first:"
  log "  docker run -d --name loomin-ollama -p 11434:11434 ollama/ollama:latest"
  log "  docker exec loomin-ollama ollama pull llama3"
  log "  docker exec loomin-ollama ollama pull mistral"
  log "  Then re-run this script."
fi

# Export embedding model
log ""
log "Exporting sentence-transformers embedding model..."
EMBED_DIR="${OUTPUT_DIR}/../models/embeddings/all-MiniLM-L6-v2"
mkdir -p "$EMBED_DIR"

if python3 -c "from sentence_transformers import SentenceTransformer" 2>/dev/null; then
  python3 - <<PYEOF
from sentence_transformers import SentenceTransformer
import os
out = os.path.expanduser("$EMBED_DIR")
print(f"Downloading all-MiniLM-L6-v2 to {out}...")
m = SentenceTransformer("all-MiniLM-L6-v2")
m.save(out)
print("Done.")
PYEOF
  log "✓ Embedding model saved to $EMBED_DIR"
else
  log "WARNING: sentence-transformers not installed. Run:"
  log "  pip install sentence-transformers"
  log "  Then re-run this script."
fi

log ""
log "All images and weights saved."
log "Transfer the entire deploy/ directory to the air-gapped VM, then run setup.sh"
