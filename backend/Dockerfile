FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY README.md ./
COPY src ./src
RUN uv sync --locked --no-dev

COPY alembic.ini ./
COPY migrations ./migrations

EXPOSE 8000
# Caddy serves the API under /api and strips the prefix; --root-path lets /api/docs find its schema.
CMD ["/app/.venv/bin/uvicorn", "running.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--root-path", "/api"]
