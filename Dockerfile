# ==============================================================================
# FISCAL MALAWI — Multi-Stage Production Dockerfile
# Ready for Hugging Face Spaces (Docker SDK, port 7860, UID 1000), Railway & Render
# ==============================================================================

# Stage 1: Build Frontend React SPA
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Production Python Runtime (serves both FastAPI API & React SPA)
FROM python:3.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860

# Hugging Face Spaces runs containers as non-root UID 1000
RUN useradd -m -u 1000 user

WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY --chown=user:user backend/ ./backend/
COPY --chown=user:user ml/ ./ml/
COPY --chown=user:user demo_data/ ./demo_data/
COPY --chown=user:user --from=frontend-builder /app/frontend/dist ./frontend/dist

RUN chown -R user:user /app

USER user
WORKDIR /app/backend
EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT', '7860') + '/health')" || exit 1

CMD ["sh", "-c", "python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860} --workers 1"]
