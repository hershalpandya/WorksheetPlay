"""Each published app's APK smoke walk plays starters that the app bundles.

Petits Pas has its own walk in scripts/smoke_test.py. Another app names its starters in its flavor
folder's smoke-test.json."""

import json
import sys
import unittest
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from app_registry import AppProfile, registry  # noqa: E402
from smoke_test import DETAILED_WALKS, PETITS_PAS_STARTERS  # noqa: E402


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def walk_starters(app: AppProfile) -> tuple[str, str]:
    """The tap-to-choose and matching starters the app's walk plays."""
    if app.id in DETAILED_WALKS:
        return PETITS_PAS_STARTERS
    plan = read(app.folder / "smoke-test.json")
    if set(plan) != {"choices", "pairs", "emptyYear"} or plan["emptyYear"] not in app.grades:
        raise AssertionError(f"{app.id}: invalid smoke-test.json")
    return plan["choices"], plan["pairs"]


class SmokePlanTest(unittest.TestCase):
    def test_each_published_app_walks_bundled_approved_starters(self) -> None:
        published = [app for app in registry().user_apps() if app.folder.is_dir()]
        self.assertIn("petits-pas", [app.id for app in published])
        for app in published:
            with self.subTest(app=app.id):
                catalogue = read(app.assets / "games/catalogue.json")["games"]
                approvals = read(app.folder / "starter-approvals.json")
                choices, pairs = walk_starters(app)
                for starter, kind in ((choices, "tap-to-choose"), (pairs, "matching")):
                    self.assertIn(f"{starter}.json", catalogue)
                    self.assertIn(starter, approvals)
                    game = read(app.assets / f"games/{starter}.json")
                    self.assertEqual(game.get("type", "tap-to-choose"), kind)


if __name__ == "__main__":
    unittest.main()
