FROM ghcr.io/astral-sh/uv:0.12.17 AS uv

FROM python:3.14-slim AS build
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.14-slim AS runtime
ENV PATH="/app/.venv/bin:$PATH" \
    HF_HOME=/var/cache/huggingface \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN groupadd --system --gid 10001 courselens \
    && useradd --system --uid 10001 --gid courselens --create-home courselens \
    && install -d -o courselens -g courselens \
        /var/cache/huggingface /var/log/courselens
COPY --from=build --chown=courselens:courselens /app/.venv /app/.venv
COPY --chown=courselens:courselens app ./app
COPY --chown=courselens:courselens alembic ./alembic
COPY --chown=courselens:courselens alembic.ini ./alembic.ini
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
