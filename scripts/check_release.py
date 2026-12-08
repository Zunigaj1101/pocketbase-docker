#!/usr/bin/env python3
"""Check upstream PocketBase releases on ganigeorgiev.com and verify checksums.txt."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ATOM_FEED_URL = "https://ganigeorgiev.com/meta/pocketbase/pocketbase/releases.atom?channel=default"
DOWNLOAD_BASE_URL = "https://ganigeorgiev.com/meta/pocketbase/pocketbase/download"
RELEASE_PAGE_BASE_URL = "https://ganigeorgiev.com/pocketbase/pocketbase/releases"
ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}
SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
TITLE_VERSION_RE = re.compile(r"\bv?(\d+\.\d+\.\d+)\b")
CHECKSUM_LINE_RE = re.compile(r"^([0-9a-f]{64})  (\S+)$")
DOCKERFILE_VERSION_RE = re.compile(r"^(ARG PB_VERSION=)(\S+)$", re.MULTILINE)
REQUIRED_PLATFORMS = ("linux_amd64", "linux_arm64")


def fetch_text(url: str, timeout: int = 30) -> str:
    """Fetch UTF-8 text content from an HTTPS URL."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "pocketbase-docker-release-checker/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def parse_semver(version: str) -> tuple[int, int, int] | None:
    """Parse strict X.Y.Z semver string into a comparable tuple."""
    match = SEMVER_RE.match(version.strip())
    if not match:
        return None
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def extract_latest_version_from_atom(atom_xml: str) -> str:
    """Return the highest stable X.Y.Z version from the PocketBase Atom feed."""
    root = ET.fromstring(atom_xml)
    versions: list[tuple[tuple[int, int, int], str]] = []

    for entry in root.findall("atom:entry", ATOM_NS):
        title_el = entry.find("atom:title", ATOM_NS)
        if title_el is None or not title_el.text:
            continue
        title = title_el.text.strip()
        # Skip pre-releases (e.g. v0.44.0-rc1)
        if "-" in title.split()[0]:
            continue
        match = TITLE_VERSION_RE.search(title)
        if not match:
            continue
        ver = match.group(1)
        parsed = parse_semver(ver)
        if parsed is not None:
            versions.append((parsed, ver))

    if not versions:
        raise ValueError("No stable PocketBase release found in Atom feed.")

    versions.sort(key=lambda item: item[0], reverse=True)
    return versions[0][1]


def parse_checksums(checksums_text: str) -> dict[str, str]:
    """Parse checksums.txt into a mapping of filename -> sha256 hex digest."""
    checksums: dict[str, str] = {}
    for raw_line in checksums_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = CHECKSUM_LINE_RE.match(line)
        if not match:
            raise ValueError(f"Unexpected checksum line format: {raw_line!r}")
        digest, filename = match.group(1), match.group(2)
        checksums[filename] = digest
    return checksums


def verify_release_assets(version: str) -> tuple[str, dict[str, str]]:
    """Fetch checksums.txt for version and verify required platform archives exist."""
    checksums_url = f"{DOWNLOAD_BASE_URL}/v{version}/checksums.txt"
    checksums_text = fetch_text(checksums_url)
    checksums = parse_checksums(checksums_text)

    found: dict[str, str] = {}
    for platform in REQUIRED_PLATFORMS:
        filename = f"pocketbase_{version}_{platform}.zip"
        if filename not in checksums:
            raise ValueError(f"Missing {filename} in {checksums_url}")
        found[platform] = checksums[filename]

    return checksums_url, found


def read_dockerfile_version(dockerfile_path: Path) -> str:
    """Read current PB_VERSION default from Dockerfile."""
    content = dockerfile_path.read_text(encoding="utf-8")
    match = DOCKERFILE_VERSION_RE.search(content)
    if not match:
        raise ValueError(f"Could not find ARG PB_VERSION=... in {dockerfile_path}")
    return match.group(2)


def update_dockerfile_version(dockerfile_path: Path, new_version: str) -> bool:
    """Update ARG PB_VERSION=... in Dockerfile. Returns True if file changed."""
    content = dockerfile_path.read_text(encoding="utf-8")
    updated, count = DOCKERFILE_VERSION_RE.subn(rf"\g<1>{new_version}", content, count=1)
    if count != 1:
        raise ValueError(f"Could not update ARG PB_VERSION=... in {dockerfile_path}")
    if updated == content:
        return False
    dockerfile_path.write_text(updated, encoding="utf-8")
    return True


def write_github_outputs(data: dict[str, str]) -> None:
    """Write key=value outputs to GITHUB_OUTPUT when running inside GitHub Actions."""
    output_path = os.environ.get("GITHUB_OUTPUT")
    if not output_path:
        return
    with open(output_path, "a", encoding="utf-8") as fh:
        for key, value in data.items():
            fh.write(f"{key}={value}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version",
        help="Explicit PocketBase version (e.g. 0.43.1) instead of checking the Atom feed.",
    )
    parser.add_argument(
        "--dockerfile",
        type=Path,
        default=Path("Dockerfile"),
        help="Path to Dockerfile (default: Dockerfile).",
    )
    parser.add_argument(
        "--update-dockerfile",
        action="store_true",
        help="Update ARG PB_VERSION in Dockerfile if latest differs.",
    )
    args = parser.parse_args()

    if args.version:
        latest_version = args.version.lstrip("v").strip()
        if parse_semver(latest_version) is None:
            print(f"Invalid semver version: {args.version}", file=sys.stderr)
            return 1
    else:
        atom_xml = fetch_text(ATOM_FEED_URL)
        latest_version = extract_latest_version_from_atom(atom_xml)

    checksums_url, digests = verify_release_assets(latest_version)
    current_version = read_dockerfile_version(args.dockerfile)
    dockerfile_changed = False
    if args.update_dockerfile and current_version != latest_version:
        dockerfile_changed = update_dockerfile_version(args.dockerfile, latest_version)

    result = {
        "current_version": current_version,
        "latest_version": latest_version,
        "tag": f"v{latest_version}",
        "version_changed": str(current_version != latest_version).lower(),
        "dockerfile_changed": str(dockerfile_changed).lower(),
        "amd64_sha256": digests["linux_amd64"],
        "arm64_sha256": digests["linux_arm64"],
        "checksums_url": checksums_url,
        "release_url": f"{RELEASE_PAGE_BASE_URL}?filter=tag%3D%27v{latest_version}%27",
    }
    write_github_outputs(result)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
