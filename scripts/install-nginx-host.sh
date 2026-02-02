#!/usr/bin/env bash
# Install host nginx config for zere.shop (proxies to scnr + scenery containers)
# Requires: nginx, certs at /etc/letsencrypt/live/zere.shop/
#
# Usage: sudo ./scripts/install-nginx-host.sh

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CONF_SRC="$REPO_ROOT/nginx/host/zere.shop.conf"
CONF_DEST="/etc/nginx/sites-available/zere.shop"

[[ $EUID -eq 0 ]] || { echo "Run with sudo"; exit 1; }
[[ -f "$CONF_SRC" ]] || { echo "Config not found: $CONF_SRC"; exit 1; }

# Stop container nginx if running (would conflict on 80/443)
podman pod stop vyzor-nginx 2>/dev/null || true

cp "$CONF_SRC" "$CONF_DEST"
# Ensure symlink exists (Debian/Ubuntu sites-enabled)
[[ -L /etc/nginx/sites-enabled/zere.shop ]] || ln -sf "$CONF_DEST" /etc/nginx/sites-enabled/zere.shop
echo "Installed $CONF_DEST"

if nginx -t 2>/dev/null; then
    systemctl reload nginx
    echo "Nginx reloaded. https://zere.shop → scnr (127.0.0.1:8080)"
else
    echo "Config test failed. Fix errors and run: sudo nginx -t && sudo systemctl reload nginx"
    exit 1
fi
