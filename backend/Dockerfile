FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /bin/uv

# The nightly backup (story 4.14): pg_dump of the server's major version, from the
# PostgreSQL apt repository, and restic, which encrypts before sending (AR41, NFR2).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
        https://www.postgresql.org/media/keys/ACCC4CF8.asc \
    && . /etc/os-release \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt ${VERSION_CODENAME}-pgdg main" \
        > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-18 restic \
    && apt-get purge -y curl gnupg && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
# The uv cache lives in a build cache mount, not in the image.
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project

COPY README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev

COPY alembic.ini ./
COPY migrations ./migrations

# DuckDB extensions are fetched at build time, never when a container starts (OQ-2).
RUN /app/.venv/bin/python -c "import duckdb; c = duckdb.connect(); c.install_extension('ducklake'); c.install_extension('postgres')"

# The dbt project comes from the named build context `dbt` (data/dbt in the repository).
COPY --from=dbt . ./dbt
COPY tools ./tools

EXPOSE 8000
# Caddy serves the API under /api and strips the prefix; --root-path lets /api/docs find its schema.
CMD ["/app/.venv/bin/uvicorn", "running.bootstrap.api:app", "--host", "0.0.0.0", "--port", "8000", "--root-path", "/api"]
