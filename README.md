# PocketBase Docker

Clean, minimal, and auditable multi-arch Docker image for [PocketBase](https://pocketbase.io/) (`v0.43.0+`), built directly from official upstream binaries hosted at [ganigeorgiev.com/pocketbase/pocketbase](https://ganigeorgiev.com/pocketbase/pocketbase) and verified against official `checksums.txt`.

## Why this image?

- **Auditable build**: Single concise [`Dockerfile`](./Dockerfile) with no opaque wrapper scripts.
- **Official binary & SHA-256 verification**: Downloads directly from `https://ganigeorgiev.com/meta/pocketbase/pocketbase/download/v<VERSION>/` and verifies `checksums.txt` before extracting.
- **Multi-architecture**: Built natively/cross-verified for `linux/amd64` and `linux/arm64`.
- **Minimal & non-root**: Based on `alpine:3` with only `ca-certificates` and `tzdata`, running as non-root user `pocketbase` (`UID/GID 1000`).
- **Supply-chain attestations**: Multi-arch manifests include BuildKit SLSA provenance (`mode=max`) and SPDX SBOMs.
- **Automated upstream tracking**: GitHub Actions checks the official Atom feed every 6 hours, validates `checksums.txt`, runs smoke tests on both architectures, creates a GitHub Release, and publishes to GHCR and Docker Hub.

## Registries & Tags

- **Docker Hub**: `zunigaj1101/pocketbase`
- **GitHub Container Registry (GHCR)**: `ghcr.io/zunigaj1101/pocketbase`

Available tags for each upstream release (for example `v0.43.1`):

- `0.43.1` (exact version)
- `0.43` (latest patch in minor series)
- `latest` (latest stable release)

## Quick Start

### Docker CLI

```bash
docker run -d \
  --name pocketbase \
  --restart unless-stopped \
  -p 8090:8090 \
  -v pb_data:/pb/pb_data \
  zunigaj1101/pocketbase:latest
```

### Docker Compose

See [`compose.yaml`](./compose.yaml):

```bash
docker compose up -d
```

Open the Admin UI / installer at `http://localhost:8090/_/`.

## Volumes & Permissions

The container runs as `pocketbase` (`1000:1000`) and exposes the following directories under `/pb`:

| Container Path | Purpose |
| --- | --- |
| `/pb/pb_data` | SQLite database, local file storage, and backups |
| `/pb/pb_migrations` | JavaScript/Go migration files |
| `/pb/pb_hooks` | JavaScript hooks (`*.pb.js`) |
| `/pb/pb_public` | Static frontend assets |

If using host bind mounts on Linux, ensure the directories are writable by UID/GID `1000`:

```bash
mkdir -p pb_data pb_migrations pb_hooks pb_public
chown -R 1000:1000 pb_data pb_migrations pb_hooks pb_public
```

## Extending the Image

Because `VOLUME` is intentionally omitted from the `Dockerfile`, you can bake migrations or hooks directly into a derived image:

```dockerfile
FROM zunigaj1101/pocketbase:0.43.1
COPY ./pb_migrations /pb/pb_migrations
COPY ./pb_hooks /pb/pb_hooks
```

## Running CLI Commands

Since `ENTRYPOINT` is `/pb/pocketbase` and `CMD` is `["serve", "--http=0.0.0.0:8090"]`, you can invoke PocketBase subcommands directly:

```bash
docker exec -it pocketbase /pb/pocketbase superuser upsert admin@example.com "your-strong-password"
```

## Local Build & Audit

Build and verify a specific version locally with Docker Buildx:

```bash
docker buildx build \
  --build-arg PB_VERSION=0.43.1 \
  --platform linux/amd64,linux/arm64 \
  .
```

Or check the upstream release feed and `checksums.txt` directly:

```bash
python3 scripts/check_release.py
```

## GitHub Actions Setup

Three workflows live under [`.github/workflows`](./.github/workflows):

1. [`ci.yml`](./.github/workflows/ci.yml): Runs Hadolint, Python unit tests, `linux/amd64` smoke tests (binary version, UID `1000`, `/api/health`), and multi-arch (`linux/amd64` + `linux/arm64`) build validation on pull requests and pushes to `main`.
2. [`check-upstream.yml`](./.github/workflows/check-upstream.yml): Polls `https://ganigeorgiev.com/meta/pocketbase/pocketbase/releases.atom?channel=default` every 6 hours (or via manual dispatch), updates `Dockerfile`, creates the `vX.Y.Z` tag, and calls `release.yml`.
3. [`release.yml`](./.github/workflows/release.yml): Runs multi-arch (`linux/amd64` + `linux/arm64`) smoke tests, builds and pushes images with provenance + SBOM attestations to GHCR (always, via `GITHUB_TOKEN`) and Docker Hub (when configured), syncs the Docker Hub README, and publishes a GitHub Release with `checksums.txt`.

### Required Repository Secrets

- `DOCKERHUB_USERNAME`: Docker Hub username (`zunigaj1101`)
- `DOCKERHUB_TOKEN`: Docker Hub Personal Access Token with **Read & Write** scope

*(If Docker Hub secrets are omitted, builds still publish cleanly to `ghcr.io/zunigaj1101/pocketbase`.)*
