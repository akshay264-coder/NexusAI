# Multi-stage Dockerfile for NexusAI FastAPI Backend
FROM python:3.11-slim AS builder

WORKDIR /build

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /build/wheels -r requirements.txt


FROM python:3.11-slim AS runtime

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    UPLOAD_STORAGE_DIR=/app/data/uploads

# Install runtime dependencies cleanly from prebuilt wheels
COPY --from=builder /build/wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels

# Create non-root service user and persistent storage directories
RUN groupadd --gid 1001 nexus \
    && useradd --uid 1001 --gid nexus --shell /bin/bash --create-home nexus \
    && mkdir -p /app/data/uploads /app/backups \
    && chown -R nexus:nexus /app

COPY --chown=nexus:nexus alembic.ini /app/alembic.ini
COPY --chown=nexus:nexus backend /app/backend
COPY --chown=nexus:nexus datasets /app/datasets
COPY --chown=nexus:nexus scripts /app/scripts

USER nexus

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/live', timeout=3)"

CMD ["sh", "-c", "alembic upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --workers 1"]
