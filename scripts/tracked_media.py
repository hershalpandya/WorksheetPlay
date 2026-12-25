#!/usr/bin/env python3
"""Fail if git tracks a recording or a golden picture (docs/adr/0017).

.gitignore does not stop « git add -f » or the merge of a branch from before they left git.
"""

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RULES = (
    (":(glob)app/src/*/assets/audio/**", (".mp3",)),
    (":(glob)app/src/test/screenshots/**", (".png", ".jpg", ".jpeg", ".webp", ".gif")),
)


def tracked_media(repo: Path) -> list[str]:
    found = []
    for pathspec, suffixes in RULES:
        listed = subprocess.run(
            ["git", "-C", str(repo), "ls-files", "-z", "--", pathspec],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        found += [path for path in listed.split("\0") if path.lower().endswith(suffixes)]
    return found


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", nargs="?", type=Path, default=REPO)
    found = tracked_media(parser.parse_args(arguments).repo)
    if not found:
        return 0
    shown = "\n  ".join(found[:10])
    print(
        f"Git tracks {len(found)} recordings or golden pictures (docs/adr/0017):\n  {shown}\n"
        "Keep them on disk only: git rm --cached <file>. Recordings are uploaded with\n"
        "python3 scripts/audio_bundles.py push --app <app-id>.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
