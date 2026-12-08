#!/usr/bin/env python3
"""Fetch and verify the latest stable PocketBase release version from ganigeorgiev.com."""

from __future__ import annotations

import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

ATOM_URL = "https://ganigeorgiev.com/meta/pocketbase/pocketbase/releases.atom?channel=default"
DOWNLOAD_BASE = "https://ganigeorgiev.com/meta/pocketbase/pocketbase/download"
ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}
SEMVER_RE = re.compile(r"\bv?(\d+)\.(\d+)\.(\d+)\b")
PRERELEASE_RE = re.compile(r"\bv?\d+\.\d+\.\d+[-+][0-9A-Za-z.-]+")


def fetch_text(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "pocketbase-docker-release-checker/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise RuntimeError(f"Unexpected HTTP {resp.status} for {url}")
        return resp.read().decode("utf-8")


def parse_latest_stable_version(atom_xml: str) -> str:
    root = ET.fromstring(atom_xml)
    candidates: list[tuple[tuple[int, int, int], str]] = []

    for entry in root.findall("atom:entry", ATOM_NS):
        title = (entry.findtext("atom:title", default="", namespaces=ATOM_NS) or "").strip()
        if not title or PRERELEASE_RE.search(title):
            continue
        match = SEMVER_RE.search(title)
        if not match:
            continue
        major, minor, patch = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
        candidates.append(((major, minor, patch), f"{major}.{minor}.{patch}"))

    if not candidates:
        raise RuntimeError("No stable semver releases found in Atom feed")

    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def verify_release_assets(version: str) -> None:
    checksums_url = f"{DOWNLOAD_BASE}/v{version}/checksums.txt"
    checksums = fetch_text(checksums_url)

    required_files = [
        f"pocketbase_{version}_linux_amd64.zip",
        f"pocketbase_{version}_linux_arm64.zip",
    ]
    for filename in required_files:
        pattern = re.compile(rf"^[0-9a-f]{{64}}  {re.escape(filename)}$", re.MULTILINE)
        if not pattern.search(checksums):
            raise RuntimeError(
                f"checksums.txt for v{version} is missing valid SHA256 entry for {filename}"
            )


def main() -> int:
    try:
        atom_xml = fetch_text(ATOM_URL)
        latest = parse_latest_stable_version(atom_xml)
        verify_release_assets(latest)
    except (urllib.error.URLError, ET.ParseError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(latest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
