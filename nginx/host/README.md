# Host Nginx for zere.shop

Uses the host's nginx (not container) to proxy to scnr (Django) and Scenery (FastAPI) containers. No privilege issues – host nginx runs as root via systemd and binds to 80/443.

## Prerequisites

- nginx installed: `sudo apt install nginx`
- Let's Encrypt certs at `/etc/letsencrypt/live/zere.shop/`
- Containers running: scnr on 8080, scenery on 8000

## Install

From scnr project root:

```bash
sudo ./scripts/install-nginx-host.sh
```

Or manually:

```bash
sudo cp nginx/host/zere.shop.conf /etc/nginx/sites-available/zere.shop
sudo ln -sf /etc/nginx/sites-available/zere.shop /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

## Deploy workflow

1. Deploy containers (no sudo): `./scripts/deploy-scnr.sh`
2. Host nginx (installed once) proxies 80/443 → 127.0.0.1:8080 and :8000
