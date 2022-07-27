# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:3.12-slim-bookworm
RUN groupadd --system meltmark && useradd --system --gid meltmark --home /data meltmark \
    && mkdir -p /data && chown meltmark:meltmark /data
COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" \
    MELTMARK_DB=/data/meltmark.db \
    MELTMARK_LOG_LEVEL=INFO
USER meltmark
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["meltmark", "health"]
ENTRYPOINT ["meltmark"]
CMD ["health"]
