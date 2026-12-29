# syntax=docker/dockerfile:1

ARG PB_VERSION=0.44.0

FROM --platform=$BUILDPLATFORM alpine:3 AS downloader

ARG PB_VERSION
ARG TARGETOS=linux
ARG TARGETARCH=amd64

# hadolint ignore=DL3018
RUN apk add --no-cache \
    ca-certificates \
    curl \
    unzip

WORKDIR /tmp/pb

RUN set -eux; \
    PB_ZIP="pocketbase_${PB_VERSION}_${TARGETOS}_${TARGETARCH}.zip"; \
    BASE_URL="https://ganigeorgiev.com/meta/pocketbase/pocketbase/download/v${PB_VERSION}"; \
    curl -fsSL "${BASE_URL}/checksums.txt" -o checksums.txt; \
    curl -fsSL "${BASE_URL}/${PB_ZIP}" -o "${PB_ZIP}"; \
    EXPECTED_SHA="$(grep -F "  ${PB_ZIP}" checksums.txt)"; \
    test -n "${EXPECTED_SHA}"; \
    printf '%s\n' "${EXPECTED_SHA}" > expected.sha256; \
    sha256sum -c expected.sha256; \
    unzip -q "${PB_ZIP}" pocketbase -d /tmp/pb/out; \
    chmod 0755 /tmp/pb/out/pocketbase

FROM alpine:3

ARG PB_VERSION

LABEL org.opencontainers.image.title="PocketBase" \
    org.opencontainers.image.description="Clean, auditable, multi-arch Docker image for PocketBase verified against official checksums.txt" \
    org.opencontainers.image.url="https://pocketbase.io" \
    org.opencontainers.image.documentation="https://pocketbase.io/docs/" \
    org.opencontainers.image.source="https://github.com/zunigaj1101/pocketbase-docker" \
    org.opencontainers.image.version="${PB_VERSION}" \
    org.opencontainers.image.licenses="MIT"

# hadolint ignore=DL3018
RUN apk add --no-cache \
    ca-certificates \
    tzdata \
    && addgroup -g 1000 -S pocketbase \
    && adduser -u 1000 -S -G pocketbase -h /pb -s /sbin/nologin pocketbase \
    && mkdir -p /pb/pb_data /pb/pb_public /pb/pb_migrations /pb/pb_hooks \
    && chown -R pocketbase:pocketbase /pb

COPY --from=downloader --chown=pocketbase:pocketbase /tmp/pb/out/pocketbase /pb/pocketbase

USER 1000:1000
WORKDIR /pb

EXPOSE 8090

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8090/api/health"]

ENTRYPOINT ["/pb/pocketbase"]
CMD ["serve", "--http=0.0.0.0:8090"]
