FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE .python-version ./
RUN uv sync --locked --no-dev --extra demo --no-install-project
COPY src ./src
COPY app.py chainlit.md ./
COPY data/docs ./data/docs
COPY .chainlit ./.chainlit
RUN uv sync --locked --no-dev --extra demo

# The app only reads the database, so it is built at image build time and the runtime user cannot change it.
RUN uv run --no-sync python -m agentic_data_analyst.seed data/speedruns.duckdb data/docs \
    && useradd --create-home --uid 10001 analyst \
    && install --directory --owner=analyst /app/logs /app/.files
USER analyst
# DuckDB keeps extensions per user; the read-only connection loads full-text search but may not download it.
RUN uv run --no-sync python -c "import duckdb; duckdb.install_extension('fts')"

EXPOSE 8000
CMD ["uv", "run", "--no-sync", "chainlit", "run", "app.py", "--headless", "--host", "0.0.0.0", "--port", "8000"]
