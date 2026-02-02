#!/usr/bin/env bash
#
# Deploy scnr (Django) - no Phoenix
# Runs: PostgreSQL, scnr (Django), Scenery, Scenery Bot
# Use with nginx for zere.shop access
#
# Usage: ./scripts/deploy.sh
#

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

echo -e "${BLUE}╔════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║     scnr (Django) Deployment - No Phoenix              ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════╝${NC}"
echo ""

# Build scnr image
echo -e "${BLUE}Building scnr (Django) image...${NC}"
if [[ -f "$REPO_ROOT/Containerfile" ]]; then
    if podman build -t localhost/vyzor-scnr:dev -f "$REPO_ROOT/Containerfile" "$REPO_ROOT"; then
        echo -e "${GREEN}✓${NC} scnr image built"
    else
        echo -e "${RED}✗${NC} Failed to build scnr image"
        exit 1
    fi
else
    echo -e "${RED}✗${NC} Containerfile not found at $REPO_ROOT"
    exit 1
fi

# Build Scenery image
echo -e "${BLUE}Building Scenery image...${NC}"
if podman build -t localhost/vyzor-scenery:dev -f "$REPO_ROOT/scenery/Containerfile" "$REPO_ROOT/scenery"; then
    echo -e "${GREEN}✓${NC} Scenery image built"
else
    echo -e "${RED}✗${NC} Failed to build Scenery image"
    exit 1
fi

# Secrets
if [[ ! -f "$REPO_ROOT/k8s/secrets.yaml" ]]; then
    echo -e "${YELLOW}Creating secrets from template...${NC}"
    cp "$REPO_ROOT/k8s/secrets.yaml.example" "$REPO_ROOT/k8s/secrets.yaml"
    echo -e "${RED}Edit k8s/secrets.yaml with real values, then re-run.${NC}"
    exit 1
fi
podman play kube "$REPO_ROOT/k8s/secrets.yaml" 2>/dev/null || true

# Deploy scnr pod
echo -e "${BLUE}Deploying scnr pod...${NC}"
if podman play kube --replace "$REPO_ROOT/k8s/vyzor-scnr-dev.yaml"; then
    echo -e "${GREEN}✓${NC} Pod deployed"
else
    echo -e "${RED}✗${NC} Deploy failed"
    exit 1
fi

# Wait for postgres, ensure scenery DB exists (idempotent on existing volume)
echo -e "${BLUE}Waiting for PostgreSQL...${NC}"
sleep 8
podman exec vyzor-scnr-dev-postgres psql -U postgres -d postgres -c "SELECT 1 FROM pg_database WHERE datname = 'scenery'" 2>/dev/null | grep -q 1 || \
  podman exec vyzor-scnr-dev-postgres psql -U postgres -d postgres -c "CREATE DATABASE scenery;" 2>/dev/null || true
echo -e "${BLUE}Running Django migrations...${NC}"
if podman exec vyzor-scnr-dev-scnr python manage.py migrate --noinput 2>/dev/null; then
    echo -e "${GREEN}✓${NC} Migrations done"
else
    echo -e "${YELLOW}⚠${NC} Migrations may have failed - check logs"
fi
# Ensure postgres password is 'postgres' so host-side c322-cli import (port 5433) works
podman exec vyzor-scnr-dev-postgres psql -U postgres -d postgres -c "ALTER USER postgres PASSWORD 'postgres';" 2>/dev/null || true

# Sync static files to repo dir (Nginx serves from here when using install-nginx-host.sh)
STATIC_HOST="$REPO_ROOT/staticfiles"
mkdir -p "$STATIC_HOST"
if podman cp vyzor-scnr-dev-scnr:/app/staticfiles/. "$STATIC_HOST/" 2>/dev/null; then
    chmod -R o+rX "$STATIC_HOST" 2>/dev/null || true
    echo -e "${GREEN}✓${NC} Static files synced to $STATIC_HOST"
else
    echo -e "${YELLOW}⚠${NC} Could not sync static from container"
fi

echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║           Deployment Complete!                         ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════════════╝${NC}"
echo ""
echo "Services:"
echo "  scnr (Django):  http://localhost:8080"
echo "  Scenery API:    http://localhost:8000"
echo "  PostgreSQL:     localhost:5433 (postgres/postgres)"
echo ""
echo "Host nginx (recommended): https://zere.shop → scnr"
echo "  sudo $REPO_ROOT/scripts/install-nginx-host.sh"
echo ""
echo "  Requires: nginx, certs at /etc/letsencrypt/live/zere.shop/"
echo ""
echo "Create admin user:"
echo "  podman exec -it vyzor-scnr-dev-scnr python manage.py createsuperuser"
echo ""
echo "Import shift reports (c322-cli → daily_revenue, visible in scnr Shift Reports):"
echo "  cd /path/to/c322-cli && ./scripts/import-to-scenery.sh /path/to/xlsb/dir"
echo ""
echo "Logs: podman logs -f vyzor-scnr-dev-scnr"
