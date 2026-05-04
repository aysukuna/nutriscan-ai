# ── Stage 1: Build ──────────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir -r requirements.txt

# ── Stage 2: Runtime ────────────────────────────────────────────
FROM python:3.11-slim

WORKDIR /app

COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

COPY backend/ ./backend/
COPY frontend/ ./frontend/

# Cloud Run sets PORT env var; default 8080
ENV PORT=8080
ENV FLASK_ENV=production
# Store SQLite in /tmp (ephemeral but functional; use Cloud SQL for production persistence)
ENV DB_PATH=/tmp/calorie_tracker.db

WORKDIR /app/backend

EXPOSE 8080

CMD exec gunicorn --bind "0.0.0.0:${PORT}" \
    --workers 2 \
    --threads 4 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile - \
    main:app
