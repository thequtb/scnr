# syntax=docker/dockerfile:1
# Containerfile for scnr - Django admin + DRF API
FROM docker.io/python:3.11-slim-bookworm

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

RUN apt-get update && apt-get install -y \
    curl \
    libpq-dev \
    gcc \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .
# Keep venv from uv sync (do not overwrite with host .venv)
ENV PATH="/app/.venv/bin:$PATH"
RUN python manage.py collectstatic --noinput 2>/dev/null || true

ENV PYTHONUNBUFFERED=1
ENV PORT=8080

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8080/health/ || exit 1

CMD ["gunicorn", "scnr.wsgi:application", "-b", "0.0.0.0:8080", "-w", "4", "--timeout", "60"]
