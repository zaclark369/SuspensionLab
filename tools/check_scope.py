#!/usr/bin/env python3
"""Guard the project's scope and framing rules.

Three things this protects, all easy to erode one well-meaning commit at a
time:

1. **Predictive-only.** The tool models the bike + rider and outputs settings.
   It must never read back the suspension's own state (see "What it will not
   do" in the README). Vocabulary from that domain appearing anywhere is a
   signal we've drifted across the line.

2. **Describe our own mechanics.** Comments and docs should say what the code
   does, not frame it as a derivation of some other product. The physics
   here is textbook statics and the polytropic gas law, written from scratch.

3. **Own the artwork and the data.** The side-view sketch is generated from
   geometry numbers at runtime; nothing in this repo is traced from, or copied
   out of, someone else's render, geometry diagram or kinematics plot. Two
   guards: a word match on scraping/tracing provenance, and a check that no
   image files appear where a downloaded picture would land.

This is a tripwire, not a proof: it matches words, so it cannot detect a
suspension-measuring feature written in different vocabulary, nor an image
pasted in as a base64 data URI. Treat a pass as "nothing obvious", not
"verified safe".

Run:  python tools/check_scope.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Directories never worth scanning (vendored, generated, or this file itself).
SKIP_DIRS = {".git", ".venv", ".venv311", "node_modules", "dist", "build",
             "__pycache__", ".pytest_cache", ".data", "tools"}
SCAN_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".md", ".yaml", ".yml"}

RULES: list[tuple[str, str]] = [
    # --- 1. predictive-only: never read the suspension's state ---
    (r"\bo-?rings?\b",
     "reads as a suspension travel indicator; we never measure the component"),
    (r"\bindicator member\b",
     "suspension travel indicator; out of scope"),
    (r"\btravel indicator\b",
     "suspension travel indicator; out of scope"),
    (r"\bloaded position\b",
     "describes observing a suspension component's state; out of scope"),
    (r"\bsag measurement\b",
     "we compute a sag TARGET, we never measure actual sag"),
    (r"\bmeasur\w*\s+(?:the\s+|actual\s+)*sag\b",
     "we compute a sag TARGET, we never measure actual sag"),
    (r"\btravel sensor\b",
     "reading suspension travel is out of scope"),
    (r"\b(?:infer|estimat|detect|track|measur)\w*\s+(?:the\s+)?"
     r"(?:suspension\s+|wheel\s+|fork\s+|shock\s+)?travel\b",
     "reading suspension travel is out of scope, by any method"),
    (r"\btravel[- ]use\b",
     "travel-use data comes from reading the suspension; out of scope"),

    # --- 2. describe our own mechanics, not someone else's product ---
    (r"\breimplementation of\b",
     "implies deriving from another product; describe the mechanics instead"),
    (r"\breverse[- ]engineer",
     "nothing here is reverse-engineered; say what the code does"),
    (r"\bclone of\b",
     "implies copying a product; describe the mechanics instead"),
    (r"\bthe article\b",
     "describe the mechanics, not the source that inspired them"),

    # --- 3. own the artwork and the data ---
    (r"\bscrap\w+\b[^\n]{0,40}?"
     r"\b(?:geometry|leverage|linkage|kinematics|silhouette|render)\b",
     "we don't scrape anyone's geometry or kinematics; see docs/bike-library.md"),
    (r"\btrac(?:e|ed|ing)\s+(?:it\s+|them\s+)?(?:from|off)\s+"
     r"(?:a\s+|the\s+)?(?:manufacturer|press|marketing|official|render|"
     r"catalog\w*|brochure|website)",
     "pivots come off a photo of YOUR bike, never a company's image"),
]

COMPILED = [(re.compile(p, re.IGNORECASE), why) for p, why in RULES]

# The rule statements themselves have to name the forbidden things in order to
# forbid them. Mark those lines so the tripwire doesn't fire on its own rules:
#   Python/TS:  # scope-check: ok
#   Markdown:   <!-- scope-check: ok -->   (invisible when rendered)
ALLOW_MARKER = "scope-check: ok"


def files() -> list[Path]:
    """What would ship: tracked files plus new ones not yet added. Ignored and
    locally excluded files (private notes) are not published, so not judged."""
    try:
        out = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=ROOT, capture_output=True, text=True, check=True).stdout
        return sorted(ROOT / p for p in out.splitlines())
    except (OSError, subprocess.CalledProcessError):   # not a git checkout
        return sorted(ROOT.rglob("*"))


def scan() -> list[str]:
    problems: list[str] = []
    for path in files():
        if not path.is_file() or path.suffix not in SCAN_SUFFIXES:
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        rel = path.relative_to(ROOT).as_posix()
        for n, line in enumerate(lines, 1):
            if ALLOW_MARKER in line:
                continue
            for pattern, why in COMPILED:
                m = pattern.search(line)
                if m:
                    # ASCII only: Windows consoles default to cp1252.
                    problems.append(f"{rel}:{n}: {m.group(0)!r} - {why}")
    return problems


# Word matching can't see a downloaded picture. The side-view sketch is drawn
# from numbers, so nothing in these trees should ever be an image; a file that
# turns up here is almost certainly someone's render or geometry diagram.
ASSET_DIRS = ("dashboard/src", "examples", "docs")
ASSET_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg",
                  ".pdf", ".ai", ".psd"}


def scan_assets() -> list[str]:
    problems = []
    for d in ASSET_DIRS:
        for path in files():
            if not path.relative_to(ROOT).as_posix().startswith(d + "/"):
                continue
            if path.is_file() and path.suffix.lower() in ASSET_SUFFIXES:
                rel = path.relative_to(ROOT).as_posix()
                problems.append(
                    f"{rel}: image file under {d}/ - the sketch is generated "
                    "from geometry, not traced or downloaded")
    return problems


def main() -> int:
    problems = scan() + scan_assets()
    if not problems:
        print("scope check: OK")
        return 0
    print("scope check FAILED\n")
    for p in problems:
        print(f"  {p}")
    print(
        "\nThese words suggest the project has drifted across a documented "
        "boundary.\nSee 'What it will not do' in README.md.\n"
        "If a match is genuinely fine, reword it or "
        "adjust RULES / ASSET_DIRS in\ntools/check_scope.py with a note "
        "saying why.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
