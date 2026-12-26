# syntax=docker/dockerfile:1.4
# docker/python.Dockerfile
# Multi-stage Dockerfile para o servidor e o batch Python (NumPy + Pillow)

FROM python:3.12-slim-bookworm AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY python/requirements.txt ./python/
RUN pip install -r python/requirements.txt
COPY python/ ./python/

# ---------------------------------------------------------------------------
# Test
# ---------------------------------------------------------------------------
FROM base AS test

COPY harness/ ./harness/
RUN python3 -m unittest python.tests.test_python_engine

# ---------------------------------------------------------------------------
# Runtime não-root
# ---------------------------------------------------------------------------
FROM base AS runtime

RUN apt-get update && apt-get install -y --no-install-recommends curl procps \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 10001 arena \
    && useradd -u 10001 -g arena -d /app -s /usr/sbin/nologin arena

USER arena:arena

ENV PORT=8083
EXPOSE 8083

CMD ["python3", "python/bin/arena-server"]
