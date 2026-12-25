"""Each app packages its own approved starters and refuses other apps' games and approvals."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

REPO = Path(__file__).resolve().parents[1]
COMMAND = REPO / "scripts/release.py"
PETITS_PAS = REPO / "app/src/petitsPas/assets/games"


class StarterRelease(unittest.TestCase):
    """The checks every non-Petits Pas app with starters must pass; subclasses name the app."""

    app: ClassVar[str]
    flavor: ClassVar[str]
    starters: ClassVar[set[str]]
    matching: ClassVar[str]

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name)
        self.games = REPO / f"app/src/{self.flavor}/assets/games"

    def release(self, *arguments: str | Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, COMMAND, *arguments], capture_output=True, text=True, cwd=REPO
        )

    def package(self, *arguments: str | Path) -> subprocess.CompletedProcess[str]:
        return self.release(
            "package-catalogue", self.workspace / "out", "--app", self.app, *arguments
        )

    @unittest.skipIf(
        os.environ.get("APPFORKIDS_FAST_TESTS") == "1",
        "skipped in fast test mode: packages and audits all starter MP3s",
    )
    def test_the_starters_package_as_this_apps_games(self) -> None:
        result = self.package("--with-media")
        self.assertEqual(result.returncode, 0, result.stderr)
        out = self.workspace / "out"
        catalogue = json.loads((out / "games/catalogue.json").read_text(encoding="utf-8"))
        self.assertEqual(set(catalogue["games"]), self.starters)
        for name in self.starters:
            game = json.loads((out / "games" / name).read_text(encoding="utf-8"))
            self.assertEqual(game["app"], self.app)
        self.assertFalse((out / "art/manifest.json").exists())

    def test_a_petits_pas_game_is_not_a_draft_for_this_app(self) -> None:
        result = self.release(
            "validate", "--app", self.app, PETITS_PAS / "compter-les-etoiles.json"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("different app", result.stderr)

    def test_a_petits_pas_game_asset_cannot_join_the_starters(self) -> None:
        sys.path.insert(0, str(REPO / "scripts"))
        from release import ReleaseError, context_for, receipt, starter_games

        starter = self.workspace / "games"
        shutil.copytree(self.games, starter)
        stars = PETITS_PAS / "compter-les-etoiles.json"
        shutil.copyfile(stars, starter / stars.name)
        catalogue = json.loads((starter / "catalogue.json").read_text(encoding="utf-8"))
        (starter / "catalogue.json").write_text(
            json.dumps({"games": [*catalogue["games"], stars.name]}), encoding="utf-8"
        )
        approvals = json.loads((REPO / f"app/src/{self.flavor}/starter-approvals.json").read_text())
        approvals["compter-les-etoiles"] = receipt(json.loads(stars.read_text()))["sha256"]
        (starter / "approvals.json").write_text(json.dumps(approvals), encoding="utf-8")
        with self.assertRaisesRegex(ReleaseError, "different app"):
            starter_games(context_for(self.app, starter))

    def test_a_starter_of_this_app_is_not_a_petits_pas_draft(self) -> None:
        result = self.release("validate", "--app", "petits-pas", self.games / self.matching)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("different app", result.stderr)

    def test_another_apps_release_selection_is_refused(self) -> None:
        selection = self.workspace / "selection.json"
        selection.write_text(
            json.dumps({"app": "petits-pas", "store": None, "games": []}), encoding="utf-8"
        )
        result = self.package("--selection", selection)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("different app", result.stderr)

    def test_a_petits_pas_approval_is_not_found_for_this_app(self) -> None:
        store = self.workspace / "approved"
        (store / "petits-pas").mkdir(parents=True)
        (store / "petits-pas/les-planetes@1.json").write_text("{}", encoding="utf-8")
        (store / "les-planetes@1.json").write_text("{}", encoding="utf-8")
        selection = self.workspace / "selection.json"
        selection.write_text(
            json.dumps({"app": self.app, "store": str(store), "games": ["les-planetes@1"]}),
            encoding="utf-8",
        )
        result = self.package("--selection", selection)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("is not approved", result.stderr)


class ProefAppReleaseTest(StarterRelease):
    app = "proef-app"
    flavor = "proefApp"
    starters = {"tel-en-koppel.json"}
    matching = "tel-en-koppel.json"

    def test_the_starter_brings_its_card_picture_and_no_recordings(self) -> None:
        result = self.package("--with-media")
        self.assertEqual(result.returncode, 0, result.stderr)
        out = self.workspace / "out"
        manifest = json.loads((out / "audio/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["clips"], {})
        self.assertTrue((out / "art/games/tel-en-koppel.webp").is_file())


# The shared checks run only through the apps above.
del StarterRelease

if __name__ == "__main__":
    unittest.main()
