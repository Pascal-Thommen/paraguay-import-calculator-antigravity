#!/usr/bin/env bash
# auto-deploy.sh — Paraguay Import Calculator v3.0
# Pollt GitHub alle 60s. Bei neuen Commits: docker-compose down → build → up.
# Usage: ./auto-deploy.sh [docker|podman]
# Pascal's infrastructure: Podman für Webapps, Docker für Hermes/OpenHands.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
COMPOSE_CMD="${1:-podman-compose}"
LOGFILE="${REPO_DIR}/deploy.log"
BRANCH="main"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOGFILE"
}

log "🚀 Auto-Deploy Watchdog gestartet (Runtime: ${COMPOSE_CMD}, Repo: ${REPO_DIR})"

while true; do
    cd "$REPO_DIR"

    # Fetch latest
    git fetch origin "$BRANCH" --quiet 2>/dev/null || {
        log "⚠️  Git fetch fehlgeschlagen — überspringe"
        sleep 60
        continue
    }

    OLD=$(git rev-parse HEAD 2>/dev/null || echo "unknown")
    NEW=$(git rev-parse "FETCH_HEAD" 2>/dev/null || echo "unknown")

    if [ "$OLD" != "$NEW" ] && [ "$NEW" != "unknown" ]; then
        log "📦 Neuer Commit: ${NEW:0:8} (alt: ${OLD:0:8})"

        # Pull changes
        git reset --hard "origin/$BRANCH" --quiet 2>/dev/null

        # Stop running containers
        log "⏸️  Stoppe Container..."
        $COMPOSE_CMD down 2>/dev/null || true

        # Cleanup stale containers
        if [ "$COMPOSE_CMD" = "podman-compose" ]; then
            podman rm -f paraguay-calc-backend paraguay-calc-frontend 2>/dev/null || true
            podman volume rm -f paraguay-calc_paraguay_data 2>/dev/null || true
        else
            docker rm -f paraguay-calc-backend paraguay-calc-frontend 2>/dev/null || true
        fi

        # Build and start
        log "🔨 Baue und starte Container..."
        if $COMPOSE_CMD up -d --build 2>&1 | tee -a "$LOGFILE"; then
            log "✅ Deployment erfolgreich — Commit ${NEW:0:8}"

            # Health checks
            sleep 5
            if curl -s --max-time 10 http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
                log "   Backend (8000): ✅"
            else
                log "   Backend (8000): ❌ — nicht erreichbar"
            fi
            if curl -s -4 --max-time 10 http://127.0.0.1:8501/ >/dev/null 2>&1; then
                log "   Frontend (8501): ✅"
            else
                log "   Frontend (8501): ❌ — nicht erreichbar"
            fi
        else
            log "❌ Build/Start fehlgeschlagen"
        fi
    fi

    sleep 60
done
