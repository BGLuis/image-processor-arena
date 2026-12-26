# syntax=docker/dockerfile:1.4
# docker/cpp.Dockerfile
# Multi-stage Dockerfile para o servidor e o batch C++ (bibliotecas nativas do sistema)

# ---------------------------------------------------------------------------
# Stage 1: Base com compilador e bibliotecas de codec
# ---------------------------------------------------------------------------
# trixie: a libavif do bookworm (0.11) não tem a API de `quality` que o encoder usa.
FROM debian:trixie-slim AS base

RUN apt-get update && apt-get install -y --no-install-recommends \
    g++ \
    make \
    pkg-config \
    libavif-dev \
    libjxl-dev \
    libpng-dev \
    libturbojpeg0-dev \
    libwebp-dev \
    zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace/cpp
COPY cpp/Makefile ./
COPY cpp/include/ ./include/
COPY cpp/src/ ./src/
COPY cpp/vendor/ ./vendor/

# ---------------------------------------------------------------------------
# Stage 2: Test (as três variantes: GCC, Clang e portável)
# ---------------------------------------------------------------------------
FROM base AS test

RUN apt-get update && apt-get install -y --no-install-recommends clang python3 \
    && rm -rf /var/lib/apt/lists/*

COPY cpp/tests/ ./tests/
COPY harness/fixtures/ /workspace/harness/fixtures/

RUN make -j"$(nproc)" all && python3 tests/test_cpp.py

# ---------------------------------------------------------------------------
# Stage 3: Builder
# ---------------------------------------------------------------------------
FROM base AS builder

# A imagem pode rodar em outra máquina: `-march=native` geraria instruções que ela talvez não tenha.
RUN case "$(uname -m)" in \
        x86_64) MARCH=x86-64-v3 ;; \
        aarch64) MARCH=armv8-a ;; \
        *) echo "arquitetura sem MARCH definido: $(uname -m)" >&2; exit 1 ;; \
    esac; \
    make -j2 MARCH="${MARCH}" bin/arena-batch bin/arena-server

# ---------------------------------------------------------------------------
# Stage 4: Runtime mínimo não-root
# ---------------------------------------------------------------------------
FROM debian:trixie-slim AS runtime

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libavif16 \
    libjxl0.11 \
    libpng16-16t64 \
    libturbojpeg0 \
    libwebp7 \
    procps \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 10001 arena \
    && useradd -u 10001 -g arena -d /app -s /usr/sbin/nologin arena

COPY --from=builder /workspace/cpp/bin/arena-server /usr/local/bin/arena-server
COPY --from=builder /workspace/cpp/bin/arena-batch /usr/local/bin/arena-batch

USER arena:arena

ENV PORT=8082
EXPOSE 8082

CMD ["/usr/local/bin/arena-server"]
