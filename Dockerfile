FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS builder

WORKDIR /build
COPY requirements.lock ./
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt pip install --no-cache-dir --require-hashes --prefix=/install -r requirements.lock
COPY scripts/install_ephemeris.py scripts/
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt PYTHONPATH=/install/lib/python3.12/site-packages python scripts/install_ephemeris.py


FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS production

ARG VERSION=dev
ARG REVISION=unknown

LABEL org.opencontainers.image.source="https://github.com/raydevkit/kerykeion" \
      org.opencontainers.image.licenses="AGPL-3.0" \
      org.opencontainers.image.revision="${REVISION}" \
      org.opencontainers.image.version="${VERSION}"

RUN useradd --system --uid 10001 --no-create-home --home-dir /nonexistent appuser

WORKDIR /app
COPY --from=builder /install /usr/local
COPY app ./app
COPY --from=builder /build/.ephemeris ./.ephemeris
COPY LICENSE ./LICENSE

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    ENVIRONMENT=production \
    APP_VERSION=${VERSION} \
    GIT_REVISION=${REVISION} \
    HOME=/tmp \
    XDG_CACHE_HOME=/tmp

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=20s --start-period=5s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5).read()"]

CMD ["python", "-m", "app.main"]
