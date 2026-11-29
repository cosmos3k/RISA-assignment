# ---- Stage 1: build the React frontend ----
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- Stage 2: FastAPI runtime serving API + built UI on one port ----
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    SPONSOROS_DB=/app/storage/sponsoros.db
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY data/raw data/raw
COPY data/config data/config
COPY scripts/ scripts/
COPY --from=web /web/dist frontend/dist
# Persistent SQLite lives here; mount a Railway Volume at /app/storage
RUN mkdir -p /app/storage
EXPOSE 8000
# Startup is idempotent: creates tables, imports the workbook once, seeds the demo once. Never resets existing data.
CMD ["sh", "-c", "exec python -m uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
