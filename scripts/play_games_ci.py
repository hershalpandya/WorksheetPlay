#!/usr/bin/env python3
"""Check the games a dispatch asks CI to play and write them as the job matrix.

Reads ``PLAY_GAMES`` (space-separated bundled game IDs) and, for a replay of one game,
``PLAY_QUESTIONS`` and ``PLAY_FORMS``. The values come from whoever started the run, so they are
read from the environment and refused unless they match a strict pattern. Prints ``games=[...]``
for ``$GITHUB_OUTPUT``.
"""

import json
import os
import re
import sys
from collections.abc import Collection, Mapping

from app_registry import PETITS_PAS, registry

GAME_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
QUESTIONS = re.compile(r"[1-9][0-9]*(?:,[1-9][0-9]*)*")
FORMS = re.compile(r"(?:[1-9][0-9]*)?[a-e](?:,(?:[1-9][0-9]*)?[a-e])*")


def bundled_games() -> set[str]:
    """The IDs of the games that a Petits Pas build holds."""
    catalogue = registry().app(PETITS_PAS).assets / "games/catalogue.json"
    names = json.loads(catalogue.read_text(encoding="utf-8"))["games"]
    return {name.removesuffix(".json") for name in names}


def matrix(environment: Mapping[str, str], bundled: Collection[str]) -> list[str]:
    """The games to play, in the order asked and without repeats; ValueError on a bad request."""
    games = list(dict.fromkeys(environment.get("PLAY_GAMES", "").split()))
    if not games:
        raise ValueError("No game to play")
    for game in games:
        if not GAME_ID.fullmatch(game) or game not in bundled:
            raise ValueError(f"Not a bundled game ID: {game!r}")
    for name, pattern in (("PLAY_QUESTIONS", QUESTIONS), ("PLAY_FORMS", FORMS)):
        value = environment.get(name, "")
        if not value:
            continue
        if not pattern.fullmatch(value):
            raise ValueError(f"Not a valid {name}: {value!r}")
        if len(games) > 1:
            raise ValueError(f"{name} replays one game, not {len(games)}")
    return games


def main() -> int:
    try:
        games = matrix(os.environ, bundled_games())
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"games={json.dumps(games)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
