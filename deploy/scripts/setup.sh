#!/usr/bin/env bash
# =============================================================================
# Loomin-Docs — Air-Gapped Bootstrap for RHEL 9
# Run as root or with sudo on a clean RHEL 9 VM (no internet required).
# All dependencies must be in the same directory as this script.
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_DIR="$SCRIPT_DIR/../docker"
LOG="$SCRIPT_DIR/setup.log"

log()  { echo "[$(date '+%H:%M:%S')] $*" | tee -a "$LOG"; }
err()  { echo "[ERROR] $*" | tee -a "$LOG"; exit 1; }
step() { echo; echo "══════════════════════════════════════"; echo "  STEP: $*"; echo "══════════════════════════════════════"; }

log "Starting Loomin-Docs bootstrap — $(date)"

# ── 1. Check root ────────────────────────────────────────────────────────────
step "Checking privileges"
[[ $EUID -eq 0 ]] || err "Run this script as root: sudo bash setup.sh"

# ── 2. Install Docker from local RPMs ────────────────────────────────────────
step "Installing Docker Engine from local RPMs"

RPM_DIR="$SCRIPT_DIR/../rpms"
[[ -d "$RPM_DIR" ]] || err "RPM directory not found: $RPM_DIR"

# Required RPMs (in dependency order)
RPMS=(
  containerd.io-*.rpm
  docker-ce-cli-*.rpm
  docker-ce-*.rpm
  docker-compose-plugin-*.rpm
)

for rpm_glob in "${RPMS[@]}"; do
  rpms_found=( "$RPM_DIR"/$rpm_glob )
  if [[ ! -f "${rpms_found[0]}" ]]; then
    log "WARNING: No RPM matching $rpm_glob — skipping (may already be installed)"
    continue
  fi
  log "Installing: $rpm_glob"
  rpm -ivh --nodeps "${rpms_found[@]}" 2>>"$LOG" || log "Already installed or skipping."
done

# ── 3. Configure and start Docker ────────────────────────────────────────────
step "Configuring Docker"
systemctl enable --now docker 2>>"$LOG" || err "Failed to start Docker daemon"
systemctl is-active docker | grep -q active || err "Docker daemon not running"
log "Docker is running: $(docker --version)"

# ── 4. Create upload directories with correct permissions ────────────────────
step "Creating persistent directories"
mkdir -p /mnt/uploads
chmod 750 /mnt/uploads
log "Created /mnt/uploads"

mkdir -p "$COMPOSE_DIR/models/embeddings"
log "Created models directory"

# ── 5. Load Docker images from .tar files ────────────────────────────────────
step "Loading Docker images from .tar archives"
IMAGES_DIR="$SCRIPT_DIR/../images"

if [[ -d "$IMAGES_DIR" ]]; then
  for tar_file in "$IMAGES_DIR"/*.tar; do
    [[ -f "$tar_file" ]] || continue
    log "Loading image: $(basename "$tar_file")"
    docker load --input "$tar_file" 2>>"$LOG" && log "✓ Loaded" || log "WARNING: Failed to load $tar_file"
  done
else
  log "WARNING: No images directory found at $IMAGES_DIR"
  log "         You may need to docker pull on an internet-connected machine first."
fi

# ── 6. Sideload Ollama model weights ─────────────────────────────────────────
step "Sideloading Ollama model weights"
WEIGHTS_DIR="$SCRIPT_DIR/../weights"

if [[ -d "$WEIGHTS_DIR" ]]; then
  # Ollama stores blobs at ~/.ollama/models/blobs/
  OLLAMA_BLOB_DIR="/var/lib/docker/volumes/deploy_ollama_data/_data/models/blobs"
  mkdir -p "$OLLAMA_BLOB_DIR"

  for blob in "$WEIGHTS_DIR"/sha256-*; do
    [[ -f "$blob" ]] || continue
    dest="$OLLAMA_BLOB_DIR/$(basename "$blob")"
    if [[ ! -f "$dest" ]]; then
      log "Copying model blob: $(basename "$blob")"
      cp "$blob" "$dest"
    else
      log "Blob already exists: $(basename "$blob")"
    fi
  done

  # Copy manifests
  MANIFEST_DIR="$WEIGHTS_DIR/manifests"
  if [[ -d "$MANIFEST_DIR" ]]; then
    OLLAMA_MANIFEST_DIR="/var/lib/docker/volumes/deploy_ollama_data/_data/models/manifests"
    cp -r "$MANIFEST_DIR/." "$OLLAMA_MANIFEST_DIR/" 2>>"$LOG" || true
    log "Manifests copied."
  fi
else
  log "WARNING: No weights directory. Models will need to be pulled inside Ollama container."
fi

# ── 7. Sideload embedding model ───────────────────────────────────────────────
step "Sideloading embedding model (all-MiniLM-L6-v2)"
EMBED_SRC="$SCRIPT_DIR/../models/embeddings/all-MiniLM-L6-v2"
EMBED_DST="$COMPOSE_DIR/models/embeddings/all-MiniLM-L6-v2"

if [[ -d "$EMBED_SRC" ]]; then
  mkdir -p "$EMBED_DST"
  cp -r "$EMBED_SRC/." "$EMBED_DST/"
  log "Embedding model copied to $EMBED_DST"
else
  log "WARNING: Embedding model not found at $EMBED_SRC"
  log "         Download it on an internet-connected machine:"
  log "         python3 -c \"from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2').save('/path/to/all-MiniLM-L6-v2')\""
fi

# ── 8. Configure firewall ─────────────────────────────────────────────────────
step "Configuring firewall"
if command -v firewall-cmd &>/dev/null; then
  firewall-cmd --permanent --add-port=3000/tcp 2>>"$LOG" || true
  firewall-cmd --permanent --add-port=8000/tcp 2>>"$LOG" || true
  firewall-cmd --reload 2>>"$LOG" || true
  log "Firewall rules added for ports 3000 and 8000"
else
  log "firewalld not found — skipping firewall config"
fi

# ── 9. Launch with Docker Compose ─────────────────────────────────────────────
step "Launching Loomin-Docs with Docker Compose"
cd "$COMPOSE_DIR"
docker compose up -d --build 2>>"$LOG" || err "docker compose failed — check $LOG"

# ── 10. Wait and verify ────────────────────────────────────────────────────────
step "Waiting for services to be healthy"
sleep 10

RETRIES=15
for i in $(seq 1 $RETRIES); do
  STATUS=$(curl -sf http://localhost:8000/api/health/ 2>/dev/null || true)
  if echo "$STATUS" | grep -q '"status":"ok"'; then
    log "✓ Backend healthy!"
    break
  fi
  log "Waiting… ($i/$RETRIES)"
  sleep 5
done

echo
echo "╔══════════════════════════════════════════════════════════╗"
echo "║          Loomin-Docs is READY!                           ║"
echo "║                                                          ║"
echo "║  Frontend:  http://$(hostname -I | awk '{print $1}'):3000            ║"
echo "║  Backend:   http://$(hostname -I | awk '{print $1}'):8000            ║"
echo "║  API Docs:  http://$(hostname -I | awk '{print $1}'):8000/docs       ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo
log "Bootstrap complete. Log: $LOG"
