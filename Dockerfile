FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CROSSCHECK_DB=/data/crosscheck.db \
    CROSSCHECK_DATA_DIR=/data

WORKDIR /app

# Install the package first so the layer caches across source edits.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install '.[postgres,duckdb,signing]'

COPY web ./web
COPY data ./data
COPY config ./config

RUN useradd --create-home --uid 10001 crosscheck \
    && mkdir -p /data \
    && chown -R crosscheck:crosscheck /data /app
USER crosscheck

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/api/health')" || exit 1

CMD ["crosscheck", "serve", "--host", "0.0.0.0"]
