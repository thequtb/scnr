# scnr

Django admin + DRF API for product/order management. Includes Scenery (AI API) and deployment for zere.shop. Standalone project – open this folder independently from Phoenix.

## Structure

```
scnr/
├── app/              # Django app (products, orders, admin)
├── scnr/             # Django project settings
├── scenery/          # AI API (FastAPI) + bot
├── k8s/              # Podman/Kubernetes manifests
├── nginx/host/       # Host nginx config for zere.shop
├── scripts/          # Deploy, nginx install, cert fix
└── etc/letsencrypt/  # Certbot deploy hook (cert perms)
```

## Local development

```bash
uv sync
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver 0.0.0.0:8080
```

## Deploy (Podman)

```bash
cp k8s/secrets.yaml.example k8s/secrets.yaml
# Edit k8s/secrets.yaml with OPENAI_API_KEY, TELEGRAM_BOT_TOKEN, INTERNAL_API_KEY

./scripts/deploy.sh
```

Runs: PostgreSQL, scnr (Django), Scenery API, Scenery Bot. Ports: 8080 (scnr), 8000 (Scenery), 5433 (PostgreSQL).

## Host nginx

Proxies https://zere.shop to scnr. Requires nginx and Let's Encrypt certs.

```bash
sudo ./scripts/install-nginx-host.sh
```

Or: `sudo cp nginx/host/zere.shop.conf /etc/nginx/sites-available/zere.shop`

## Create admin

```bash
podman exec -it vyzor-scnr-dev-scnr python manage.py createsuperuser
```
