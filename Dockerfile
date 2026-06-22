FROM python:3.11-slim

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Copy dependency manifest first for layer caching
COPY pyproject.toml .python-version ./

# Install dependencies into the system Python (no venv needed inside Docker)
RUN uv pip install --system --no-cache \
    fastapi \
    "uvicorn[standard]" \
    "pydantic>=2" \
    fastmcp \
    httpx \
    python-dotenv \
    redis

# Copy source
COPY app/ ./app/

# Create data dir (will be overridden by a mounted volume in production)
RUN mkdir -p /data

ENV DATA_DIR=/data
ENV PORT=8000

EXPOSE 8000

CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT}
