"""Every bundled game keeps its card picture, and the conjugation games keep every clip (#219).

Clips and pictures used to go missing at random when a game gained forms. These checks read the
bundled catalogue, so a new form without its recording fails before review rather than on the
tablet.
"""

import json
import sys
import unittest
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from app_registry import registry  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "app/src/main/assets/art"
FULLY_VOICED_TOPICS = {"conjugation"}
# « Quelle phrase est bien écrite ? » shows misspelled sentences. Speech cannot carry a
# misspelling: Gemini reads « Nous veulons jouer » as « Nous voulons jouer », giving the answer
# away. These questions voice their prompt and feedback, never their choices.
SPELLING_PROMPT = "Quelle phrase est "


def voices_choices(form: dict[str, Any]) -> bool:
    return not form["prompt"].startswith(SPELLING_PROMPT)


def forms(game: dict[str, Any]) -> list[dict[str, Any]]:
    if game["type"] == "matching":
        return [
            pair for pairs in [game["pairs"], *game.get("pairVariations", [])] for pair in pairs
        ]
    if game["type"] == "sorting":
        return [
            item for items in [game["items"], *game.get("itemVariations", [])] for item in items
        ]
    return [form for q in game["questions"] for form in [q, *q.get("variations", [])]]


def voiced_texts(game: dict[str, Any]) -> list[tuple[str, str | None, str | None]]:
    """(where, displayed text, clip key) for every text a 🔊 reads; None for a silent choice."""
    texts: list[tuple[str, str | None, str | None]] = [
        ("title", game["title"], f"game-{game['id']}-title"),
        ("instructions", game["instructions"], f"game-{game['id']}-instructions"),
    ]
    presentation = game.get("presentation", {})
    texts.append(
        (
            "completionMessage",
            game["completionMessage"],
            presentation.get("completionMessage", {}).get("clip"),
        )
    )
    texts.append(
        (
            "workedExample",
            game["workedExample"],
            presentation.get("workedExample", {}).get("clip", f"game-{game['id']}-worked-example"),
        )
    )
    if game["type"] == "sorting":
        texts.extend(
            (
                "basket label",
                basket["label"],
                basket.get("presentation", {}).get("label", {}).get("clip"),
            )
            for basket in game["baskets"]
        )
    for number, form in enumerate(forms(game), 1):
        own = form.get("presentation", {})
        if game["type"] == "matching":
            roles = [(role, form[role]) for role in ("left", "right")]
        elif game["type"] == "sorting":
            roles = [("text", form["text"])]
        else:
            roles = [("prompt", form["prompt"])]
            if voices_choices(form):
                roles += [(f"choice-{i}", c) for i, c in enumerate(form["choices"], 1)]
            else:
                roles += [(f"choice-{i}", None) for i in range(1, len(form["choices"]) + 1)]
        roles += [(role, form[role]) for role in ("correctFeedback", "retryFeedback")]
        for role, text in roles:
            texts.append((f"form {number} {role}", text, own.get(role, {}).get("clip")))
    return texts


class GameAssetTest(unittest.TestCase):
    def test_bundled_games_have_their_pictures_and_clips(self) -> None:
        for app in registry().apps:
            games_dir = app.assets / "games"
            catalogue = games_dir / "catalogue.json"
            if not catalogue.is_file():
                continue
            manifest = json.loads((app.assets / "audio/manifest.json").read_text())["clips"]
            for name in json.loads(catalogue.read_text())["games"]:
                game = json.loads((games_dir / name).read_text())
                with self.subTest(app=app.id, game=game["id"]):
                    self.assertTrue(
                        (ART / "games" / f"{game['id']}.webp").is_file(),
                        f"{game['id']} has no card picture",
                    )
                    if app.test_only:
                        # No recordings for an app nobody is given; the next test keeps it so.
                        continue
                    topics = {t for c in game.get("classification", []) for t in c["topics"]}
                    texts: list[tuple[str, str | None, str | None]] = [
                        (f"story {part}", game["story"][part], f"game-{game['id']}-story-{part}")
                        for part in ("intro", "ending")
                    ]
                    if topics & FULLY_VOICED_TOPICS or game["type"] == "sorting":
                        texts.extend(voiced_texts(game))
                    missing = []
                    for where, text, key in texts:
                        if text is None:  # a spelling choice: it must stay silent
                            if key:
                                missing.append(f"{where}: a misspelled choice has clip {key}")
                            continue
                        clip = manifest.get(key) if key else None
                        if clip is None or clip["text"] != text:
                            missing.append(f"{where}: {text!r} ({key})")
                        elif not (app.assets / "audio" / f"{key}.mp3").is_file():
                            missing.append(f"{where}: {key}.mp3 is not bundled")
                    self.assertEqual([], missing)

    def test_test_only_apps_have_no_recordings(self) -> None:
        for app in registry().apps:
            if not app.test_only:
                continue
            with self.subTest(app=app.id):
                audio = app.assets / "audio"
                self.assertEqual([path.name for path in audio.iterdir()], ["manifest.json"])
                manifest = json.loads((audio / "manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest, {"required": {}, "clips": {}})


if __name__ == "__main__":
    unittest.main()
