# AutoInsight AI - cloud deploy image (backend API + built frontend in one service)
# Build context = project root (autoinsight-ai/), see render.yaml
FROM python:3.12-slim

WORKDIR /app

# Backend deps
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Backend code + built frontend (frontend/dist must exist before docker build)
COPY backend/app ./backend/app
COPY backend/alembic ./backend/alembic
COPY backend/alembic.ini ./backend/alembic.ini
COPY frontend/dist ./frontend/dist

# SQLite lives here; mount a persistent disk at /app/backend/data on the cloud host
RUN mkdir -p /app/backend/data
VOLUME ["/app/backend/data"]

ENV PORT=8301
EXPOSE 8301

WORKDIR /app/backend
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]