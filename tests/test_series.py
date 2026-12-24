"""Checks app/src/petitsPas/assets/series.json against catalogue.json and French typography."""

import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import languages  # noqa: E402


class SeriesMetadataTest(unittest.TestCase):
    def test_petits_pas_series_metadata_is_valid(self) -> None:
        assets = REPO / "app/src/petitsPas/assets"
        catalogue_raw = json.loads((assets / "games/catalogue.json").read_text(encoding="utf-8"))
        catalogue_ids = {name.removesuffix(".json") for name in catalogue_raw["games"]}
        data = json.loads((assets / "series.json").read_text(encoding="utf-8"))
        series_list = data["series"]
        self.assertGreater(len(series_list), 0)

        seen_series: set[str] = set()
        seen_games: set[str] = set()
        fr = languages.by_code("fr")

        for entry in series_list:
            sid = entry["id"]
            self.assertTrue(sid)
            self.assertNotIn(sid, seen_series, f"Duplicate series id: {sid}")
            seen_series.add(sid)

            title = entry["title"]
            description = entry["description"]
            self.assertTrue(title.strip())
            self.assertTrue(description.strip())
            self.assertEqual(
                [],
                fr.typography_findings({"title": title, "objective": description}),
                f"Typography issue in series {sid}: {title!r} / {description!r}",
            )

            game_ids = entry["games"]
            self.assertGreaterEqual(len(game_ids), 2, f"Series {sid} must contain at least 2 games")
            for game_id in game_ids:
                self.assertIn(game_id, catalogue_ids, f"Unknown game {game_id} in series {sid}")
                self.assertNotIn(game_id, seen_games, f"Game {game_id} listed in multiple series")
                seen_games.add(game_id)

            picture = entry["picture"]
            self.assertIn(picture, catalogue_ids, f"Unknown picture game {picture} in {sid}")


if __name__ == "__main__":
    unittest.main()
