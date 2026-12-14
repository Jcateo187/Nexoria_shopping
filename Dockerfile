FROM python:3.12-slim

WORKDIR /app

# Install curl, unzip, and CA certs so Reflex can install Bun and talk to Supabase over HTTPS
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    unzip \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY . .

# Pre-build the production Nexoria frontend bundle during image build using Bun (no Node.js required)
ENV REFLEX_USE_NPM=0
ENV REFLEX_TELEMETRY_ENABLED=false
RUN reflex export --frontend-only --no-zip --no-ssr

# Runtime environment: serve compiled frontend + WebSocket Python backend on a single port
# Single worker keeps RAM low (Render Free 512MB) and preserves in-process real-time cross-tab sync
ENV REFLEX_ENV_MODE=prod
ENV __REFLEX_SKIP_COMPILE=1
ENV __REFLEX_MOUNT_FRONTEND_COMPILED_APP=1
ENV GRANIAN_WORKERS=1
ENV PORT=8000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD curl -fsS http://127.0.0.1:${PORT:-8000}/health || exit 1

CMD ["sh", "-c", "python -m granian --interface asgi --factory reflex.utils.exec:_backend_app --host 0.0.0.0 --port ${PORT:-8000} --workers ${GRANIAN_WORKERS:-1}"]
