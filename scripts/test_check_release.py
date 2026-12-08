#!/usr/bin/env python3
"""Unit tests for scripts/check_release.py."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from check_release import (
    extract_latest_version_from_atom,
    parse_checksums,
    read_dockerfile_version,
    update_dockerfile_version,
)

SAMPLE_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>pocketbase/pocketbase releases (default)</title>
  <entry>
    <title>v0.44.0-rc1 release</title>
  </entry>
  <entry>
    <title>v0.43.1 release</title>
  </entry>
  <entry>
    <title>v0.43.0 release</title>
  </entry>
</feed>
"""

SAMPLE_CHECKSUMS = """\
1e36956cd0bffa047fc62974cb42d190964eb33658952c9dbf9bd3aa3d5b3d2f  pocketbase_0.43.1_linux_amd64.zip
40ca5775a17bd2d8d92e5caac839e8e3a7e560043648dcb00f00bf6dc3ae80a0  pocketbase_0.43.1_linux_arm64.zip
"""


class CheckReleaseTests(unittest.TestCase):
    def test_extract_latest_stable_ignores_prerelease(self) -> None:
        self.assertEqual(extract_latest_version_from_atom(SAMPLE_ATOM), "0.43.1")

    def test_parse_checksums(self) -> None:
        parsed = parse_checksums(SAMPLE_CHECKSUMS)
        self.assertEqual(
            parsed["pocketbase_0.43.1_linux_amd64.zip"],
            "1e36956cd0bffa047fc62974cb42d190964eb33658952c9dbf9bd3aa3d5b3d2f",
        )
        self.assertEqual(
            parsed["pocketbase_0.43.1_linux_arm64.zip"],
            "40ca5775a17bd2d8d92e5caac839e8e3a7e560043648dcb00f00bf6dc3ae80a0",
        )

    def test_dockerfile_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            df = Path(tmpdir) / "Dockerfile"
            df.write_text("ARG PB_VERSION=0.43.0\nFROM alpine:3\n", encoding="utf-8")
            self.assertEqual(read_dockerfile_version(df), "0.43.0")
            self.assertTrue(update_dockerfile_version(df, "0.43.1"))
            self.assertEqual(read_dockerfile_version(df), "0.43.1")
            self.assertFalse(update_dockerfile_version(df, "0.43.1"))


if __name__ == "__main__":
    unittest.main()
