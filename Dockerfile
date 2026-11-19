# AI Job Prep: backend + built frontend in one image.
# Voice (Kokoro) runs as a separate container; see docker-compose.yml.

# ---- frontend ------------------------------------------------------------------
FROM node:24-slim AS frontend
# The browser voice depends on transformers.js, which also lists onnxruntime-node (used only
# under Node); don't let its install script download CUDA binaries we never use.
ENV ONNXRUNTIME_NODE_INSTALL_CUDA=skip
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- backend -------------------------------------------------------------------
FROM python:3.12-slim AS app
COPY --from=ghcr.io/astral-sh/uv:0.12.23 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
# "hosted" adds the Postgres driver and S3 client (ADR-012); the desktop app skips them.
RUN uv sync --frozen --no-dev --extra hosted --no-install-project
COPY backend/src ./src
RUN uv sync --frozen --no-dev --extra hosted --no-editable

COPY --from=frontend /src/frontend/dist /app/static

RUN useradd --create-home --uid 10001 jobprep && mkdir -p /data && chown jobprep /data
USER jobprep

ENV PATH=/opt/venv/bin:$PATH \
    JOBPREP_DATA_DIR=/data \
    JOBPREP_STATIC_DIR=/app/static \
    JOBPREP_SECRETS_BACKEND=file \
    JOBPREP_HOST=0.0.0.0 \
    JOBPREP_PORT=8000
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s \
  CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8000/api/health'); sys.exit(0)"
CMD ["jobprep-serve", "--host", "0.0.0.0", "--port", "8000"]
