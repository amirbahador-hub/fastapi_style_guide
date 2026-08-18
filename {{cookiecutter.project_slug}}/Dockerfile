ARG PYTHON_VERSION={{ cookiecutter.python_version }}

# --- builder: resolve dependencies into a plain venv ------------------------
FROM python:${PYTHON_VERSION}-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    POETRY_VERSION=2.2.0 \
    POETRY_VIRTUALENVS_CREATE=false

WORKDIR /usr/src/app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/* \
    && pip install "poetry==${POETRY_VERSION}" poetry-plugin-export

COPY pyproject.toml poetry.lock* ./

# `poetry export` refuses to run without a lock file. Committing one is the
# right thing to do -- the build is only reproducible if you do -- but a freshly
# generated project has not run `poetry lock` yet, so fall back to resolving.
RUN [ -f poetry.lock ] || poetry lock

RUN poetry export --without dev --without-hashes -f requirements.txt -o /tmp/requirements.txt \
    && python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt

# --- runtime ----------------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim AS runtime

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /usr/src/app

COPY --from=builder /opt/venv /opt/venv

COPY ./app/ ./app/
COPY ./cli/ ./cli/
COPY ./alembic/ ./alembic/
COPY ./alembic.ini ./alembic.ini

# Runs unprivileged: nothing in the image needs to write to it.
RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /usr/src/app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health/').status == 200 else 1)"

CMD ["python", "-m", "cli", "serve"]
