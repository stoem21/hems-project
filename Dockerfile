# ─────────────────────────────────────────────────────────────────────────────
# Stage 1 — Build the React frontend
# ─────────────────────────────────────────────────────────────────────────────
FROM node:20-slim AS frontend-builder

WORKDIR /app/hems-frontend

# Install deps before copying source so this layer is cached
COPY hems-frontend/package*.json ./
RUN npm ci

COPY hems-frontend/ ./

# vite.config.js sets outDir: "../hems-backend/dist" (relative to hems-frontend/),
# which resolves to /app/hems-backend/dist inside the build container.
RUN mkdir -p /app/hems-backend && npm run build


# ─────────────────────────────────────────────────────────────────────────────
# Stage 2 — Production backend
#
# Uses python:3.11-slim to match the hems-backend/.venv Python version (3.11.15).
# The venv itself cannot be copied because it contains macOS ARM64 binaries.
# Instead we pin every package to the exact version from `pip freeze` in
# requirements-lock.txt so the installed environment is identical, just built
# from Linux wheels pulled from PyPI.
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.11-slim AS backend

WORKDIR /app

# gcc/g++ are required to compile a few tianshou/numba C extensions on Linux
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc g++ \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only PyTorch (no version pin — picks the latest wheel on the CPU index).
# Using --index-url forces the CPU-only index so pip never pulls the multi-GB CUDA variant.
RUN pip install --no-cache-dir \
        torch --index-url https://download.pytorch.org/whl/cpu

# Install all other dependencies at the exact versions from the local venv
COPY hems-backend/requirements-lock.txt ./
RUN pip install --no-cache-dir -r requirements-lock.txt

# Install mlflow separately so pip can resolve a version compatible with pandas==3.0.3
# (mlflow==2.17.2 declared pandas<3; a newer release lifted that restriction)
RUN pip install --no-cache-dir "mlflow>=2.18"

# Application source
COPY hems-backend/main.py \
     hems-backend/agent_loader.py \
     hems-backend/data_config.py \
     hems-backend/hems_env.py \
     ./

# Agent checkpoints.
# hems-backend/agents is a symlink to ../agent/ on the host; Docker cannot
# follow symlinks, so we copy the real directory directly as agents/.
COPY agent/ ./agents/

# Built React app from Stage 1
COPY --from=frontend-builder /app/hems-backend/dist ./dist/

# The 962 MB dataset is NOT baked into the image — mount it at runtime:
#   ./data:/app/data:ro
# main.py expects the file at /app/data/full_dataset.csv

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
