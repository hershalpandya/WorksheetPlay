"""Adding a game to the catalogue changes nothing the screenshot tests draw.

The pictures behind screenshot-fingerprints.txt come from the app that screenshots.py builds, and a
new game could reach them only through the files release.py packages for that build. This adds a
game to a copy of Petits Pas, in a series of its own and as a new part of an existing one, and
packages it as that build does, without the media: the games, catalogue, vocabulary and archived
rounds come out byte for byte the same. Only series.json, copied as it is, changes, in a series
that names no game of the screenshot build. The media are copied as they are too; release.py makes
a new game's clips be named « game-<its id>-… », which no test game asks for. CI's `screenshots.py
verify` still draws every pull request's screens.
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import app_registry
import release
import screenshots

NEW = "jeu-ajoute-par-le-test"


@contextmanager
def copied_app() -> Iterator[Path]:
    """Petits Pas without its recordings, in a folder release.py takes for the app's own."""
    with tempfile.TemporaryDirectory() as temporary:
        app = Path(temporary) / "petitsPas"
        shutil.copytree(
            app_registry.APP_SOURCES / "petitsPas", app, ignore=shutil.ignore_patterns("audio")
        )
        with patch.object(app_registry, "APP_SOURCES", Path(temporary)):
            yield app


def add_game(app: Path, series_id: str | None = None) -> None:
    """Add a game in a series of its own, or as the last part of an existing one."""
    games = app / "assets/games"
    copied = (games / "compter-les-etoiles.json").read_text(encoding="utf-8")
    game = json.loads(copied.replace("game-compter-les-etoiles-", f"game-{NEW}-"))
    game["id"] = NEW
    (games / f"{NEW}.json").write_text(json.dumps(game), encoding="utf-8")
    catalogue = json.loads((games / "catalogue.json").read_text(encoding="utf-8"))
    catalogue["games"].append(f"{NEW}.json")
    (games / "catalogue.json").write_text(json.dumps(catalogue), encoding="utf-8")
    digest = release.receipt(game)["sha256"]
    approvals = json.loads((app / "starter-approvals.json").read_text(encoding="utf-8"))
    approvals[NEW] = digest
    (app / "starter-approvals.json").write_text(json.dumps(approvals), encoding="utf-8")
    series = json.loads((app / "assets/series.json").read_text(encoding="utf-8"))
    if series_id is None:
        series["series"].append({**series["series"][0], "id": NEW, "picture": NEW, "games": [NEW]})
    else:
        next(item for item in series["series"] if item["id"] == series_id)["games"].append(NEW)
    (app / "assets/series.json").write_text(json.dumps(series), encoding="utf-8")


def package(output: Path, test_starters: str) -> dict[str, bytes]:
    """What `release.py package-catalogue` writes, as Gradle runs it, without the media."""
    arguments = ["release.py", "package-catalogue", str(output), "--app", "petits-pas"]
    with (
        patch.object(sys, "argv", arguments),
        patch.dict(os.environ, {"APPFORKIDS_TEST_STARTERS": test_starters}),
    ):
        assert release.main() == 0
    return {
        path.relative_to(output).as_posix(): path.read_bytes()
        for path in output.rglob("*")
        if path.is_file()
    }


class NewGameGoldensTest(unittest.TestCase):
    def test_a_new_game_reaches_the_app_but_not_the_screenshot_build(self) -> None:
        # A series of its own, and a new part of an existing one.
        for series_id in (None, "planetes"):
            with (
                self.subTest(series=series_id),
                copied_app() as app,
                tempfile.TemporaryDirectory() as temporary,
            ):
                out = Path(temporary)
                shipped = package(out / "shipped", "")
                screens = package(out / "screens", "1")
                add_game(app, series_id)
                self.assertIn(f"games/{NEW}.json", package(out / "shipped-after", ""))
                self.assertNotIn(f"games/{NEW}.json", shipped)
                after = package(out / "screens-after", "1")
                [games] = [
                    series["games"]
                    for series in json.loads(after.pop("series.json"))["series"]
                    if NEW in series["games"]
                ]
                screens.pop("series.json")
                self.assertEqual(screens, after)
                self.assertFalse({f"games/{game}.json" for game in games} & screens.keys())

    def test_screenshots_are_drawn_from_that_build(self) -> None:
        seen = []

        def run(command: list[str], **options: object) -> object:
            environment = options["env"]
            assert isinstance(environment, dict)
            seen.append(environment["APPFORKIDS_TEST_STARTERS"])
            raise KeyboardInterrupt

        with tempfile.TemporaryDirectory() as temporary, self.assertRaises(KeyboardInterrupt):
            screenshots.render(Path(temporary), run)  # type: ignore[arg-type]
        self.assertEqual(["1"], seen)


if __name__ == "__main__":
    unittest.main()
