#!/usr/bin/env python3
"""Copies core/data/*.json into game/data/, the named table positions from
core/tests/fixtures/positions/ into game/data/positions/ (the harness loads them), the rules
fixtures from core/tests/fixtures/rules/ into game/data/rules/ (the game's tests use them as engine
answers), and writes game/data/build_info.json.

    python scripts/sync_data.py        # OFS_BUILD_NUMBER sets the build number (default "dev")

The game embeds its own copy so exports never reach outside res://.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "core" / "data"
TARGET = ROOT / "game" / "data"
POSITIONS = ROOT / "core" / "tests" / "fixtures" / "positions"
RULES = ROOT / "core" / "tests" / "fixtures" / "rules"
BREAKS = SOURCE / "breaks"


def project_version() -> str:
    text = (ROOT / "game" / "project.godot").read_text(encoding="utf-8")
    match = re.search(r'^config/version="([^"]+)"', text, re.MULTILINE)
    if not match:
        raise SystemExit("game/project.godot has no application/config/version")
    return match.group(1)


def git_sha() -> str:
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"git rev-parse HEAD failed: {result.stderr.strip()}")
    return result.stdout.strip()


def git_dirty() -> bool:
    # game/data is this script's own output, so it never counts.
    result = subprocess.run(["git", "status", "--porcelain", "--", ".", ":(exclude)game/data"],
                            cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"git status failed: {result.stderr.strip()}")
    return bool(result.stdout.strip())


def write(path: Path, data: bytes) -> None:
    # An unchanged file keeps its timestamp, so Godot sees nothing to reimport.
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)


def main() -> int:
    TARGET.mkdir(parents=True, exist_ok=True)
    sources = sorted(SOURCE.glob("*.json"))
    wanted = {path.name for path in sources} | {"build_info.json"}
    for stale in TARGET.glob("*.json"):
        if stale.name not in wanted:
            stale.unlink()
    for path in sources:
        write(TARGET / path.name, path.read_bytes())
    positions = sorted(POSITIONS.glob("*.json"))
    (TARGET / "positions").mkdir(exist_ok=True)
    for stale in (TARGET / "positions").glob("*.json"):
        if stale.name not in {path.name for path in positions}:
            stale.unlink()
    for path in positions:
        write(TARGET / "positions" / path.name, path.read_bytes())
    rules = sorted(RULES.glob("*.json"))
    (TARGET / "rules").mkdir(exist_ok=True)
    for stale in (TARGET / "rules").glob("*.json"):
        if stale.name not in {path.name for path in rules}:
            stale.unlink()
    for path in rules:
        write(TARGET / "rules" / path.name, path.read_bytes())
    breaks = sorted(BREAKS.glob("*.json"))
    (TARGET / "breaks").mkdir(exist_ok=True)
    for stale in (TARGET / "breaks").glob("*.json"):
        if stale.name not in {path.name for path in breaks}:
            stale.unlink()
    for path in breaks:
        write(TARGET / "breaks" / path.name, path.read_bytes())
    info = {
        "version": project_version(),
        "build_number": os.environ.get("OFS_BUILD_NUMBER") or "dev",
        "git_sha": git_sha(),
        "git_dirty": git_dirty(),
    }
    write(TARGET / "build_info.json", (json.dumps(info, indent=2) + "\n").encode("utf-8"))
    print(f"synced {len(sources)} data files, {len(positions)} positions; build {info['version']} ({info['build_number']}) "
          f"{info['git_sha'][:12]}{' with uncommitted changes' if info['git_dirty'] else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
