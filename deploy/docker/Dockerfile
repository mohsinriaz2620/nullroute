# Stage 1: Build React + TypeScript frontend
FROM node:20-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci || npm install
COPY frontend/ ./
RUN npm run build

# Stage 2: Python 3.12 runtime image (non-root)
FROM python:3.12-slim AS runtime
WORKDIR /app

RUN useradd --system --create-home --uid 10001 nullroute

COPY pyproject.toml README.md LICENSE ./
COPY src/ ./src/
COPY configs/ ./configs/
COPY --from=frontend-builder /build/src/nullroute/web/static ./src/nullroute/web/static

RUN pip install --no-cache-dir ".[uvloop]" && \
    mkdir -p /app/data/blocklists /app/data/certs && \
    chown -R nullroute:nullroute /app

USER nullroute

EXPOSE 53/udp 53/tcp 853/tcp 443/tcp 8080/tcp 9090/tcp
ENTRYPOINT ["python", "-m", "nullroute"]
CMD ["--config", "configs/nullroute.yaml"]
