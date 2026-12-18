# syntax=docker/dockerfile:1.7
#
# AfroUrban backend image. Build context: backend/.
#
#   dev   - local development (Compose local override): dev tools, runserver_plus
#   prod  - production (Swarm): gunicorn, no compilers or network tools, static
#           files collected at build time, non-root
#
# docker build --target prod -t afrourban-backend:local backend
# Design: docs/features/infrastructure/design.md (FR-1, FR-2, FR-3).

ARG PYTHON_IMAGE=python:3.13-slim

# ------------------------------------------------------------------ base
FROM ${PYTHON_IMAGE} AS base

ENV PYTHONFAULTHANDLER=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONHASHSEED=random \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN groupadd --gid 1000 afrourban \
    && useradd --uid 1000 --gid afrourban --create-home --shell /bin/bash afrourban

WORKDIR /app

# ------------------------------------------------------------------ builder
# Compiles and installs main + prd dependencies into the system site-packages.
FROM base AS builder

ENV POETRY_VERSION=2.2.1 \
    POETRY_NO_INTERACTION=1 \
    POETRY_VIRTUALENVS_CREATE=false \
    POETRY_CACHE_DIR=/tmp/poetry-cache

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/* \
    && python -m venv /opt/poetry \
    && /opt/poetry/bin/pip install "poetry==${POETRY_VERSION}" \
    && ln -s /opt/poetry/bin/poetry /usr/local/bin/poetry
# Poetry lives in its own venv (not copied to prod). With virtualenvs.create=false
# Poetry 2 installs into the python on PATH, i.e. the system site-packages.

COPY pyproject.toml poetry.lock ./
RUN poetry install --no-root --only=main,prd \
    && rm -rf "${POETRY_CACHE_DIR}"

# ------------------------------------------------------------------ dev
FROM builder AS dev

ENV DJANGO_SETTINGS_MODULE=config.settings.local

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 gettext git curl vim \
    && rm -rf /var/lib/apt/lists/* \
    && poetry install --no-root --only=dev \
    && rm -rf "${POETRY_CACHE_DIR}"

COPY --chmod=755 docker/entrypoint docker/start docker/start-celerybeat docker/start-flower /usr/local/bin/
COPY --chown=afrourban:afrourban . /app

USER afrourban
EXPOSE 8000
ENTRYPOINT ["entrypoint"]
CMD ["start"]

# ------------------------------------------------------------------ prod
FROM base AS prod

ARG RELEASE_ID=dev
ENV DJANGO_ENV=production \
    DJANGO_SETTINGS_MODULE=config.settings.production \
    RELEASE_ID=${RELEASE_ID} \
    SENTRY_RELEASE=${RELEASE_ID}

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 gettext \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
RUN rm -f /usr/local/bin/poetry
COPY --chmod=755 docker/entrypoint docker/start-celerybeat /usr/local/bin/
COPY --chown=afrourban:afrourban . /app

# Static files are baked into the image (WhiteNoise serves them). The values below
# exist only for this RUN step so production settings import; none reach the image.
RUN SECRET_KEY="$(printf 'build-only-not-a-secret-%040d' 0 | base64 -w0)" \
    DJANGO_ALLOWED_HOSTS=build.invalid \
    python manage.py collectstatic --noinput \
    && chown -R afrourban:afrourban /app/staticfiles

USER afrourban
EXPOSE 8000
ENTRYPOINT ["entrypoint"]
CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers ${GUNICORN_WORKERS:-3} --timeout 30 --access-logfile - --forwarded-allow-ips='*'"]
