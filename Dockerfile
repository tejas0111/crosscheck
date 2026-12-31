FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CROSSCHECK_DB=/app/var/live-data/crosscheck.db \
    CROSSCHECK_DATA_DIR=/app/var/live-data \
    CROSSCHECK_METRIC_CONTRACTS=/app/var/live-data/metric_contracts.json \
    CROSSCHECK_RECONCILIATION=/app/var/live-data/reconciliation.json

WORKDIR /app

# Copy assets before pip install so force-include in pyproject.toml can find web/data/config.
COPY pyproject.toml README.md ./
COPY src ./src
COPY web ./web
COPY data ./data
COPY config ./config
COPY deploy/deploy-live-data.tar.gz ./deploy-live-data.tar.gz

RUN tar -xzf deploy-live-data.tar.gz -C /app/var/ && rm deploy-live-data.tar.gz \
    && chown -R crosscheck:crosscheck /data /app/var/live-data /app

RUN useradd --create-home --uid 10001 crosscheck \
    && mkdir -p /data \
    && chown -R crosscheck:crosscheck /data /app
USER crosscheck

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/api/health')" || exit 1

CMD ["crosscheck", "serve", "--host", "0.0.0.0"]
