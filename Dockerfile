# ---- Frontend build stage ----
FROM node:20-alpine AS frontend-build
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- Backend runtime stage ----
FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# uv for fast installs
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock* README.md ./
RUN uv sync --frozen --no-dev || uv sync --no-dev

COPY src/ ./src/
COPY seed/ ./seed/

# Place built frontend where FastAPI will serve it
COPY --from=frontend-build /frontend/dist ./frontend_dist

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "soc.main:app", "--host", "0.0.0.0", "--port", "8000"]
