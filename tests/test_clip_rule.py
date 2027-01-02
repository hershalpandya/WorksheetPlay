"""Check the clip rule from the fourth grade: what a definition may name and what must stay silent.

The small games here also serve the recording tool's tests.
"""

import copy
import sys
import unittest
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import clip_rule  # noqa: E402
import game_clips  # noqa: E402
from jsonio import DataError  # noqa: E402


def frame(kind: str, **parts: Any) -> dict[str, Any]:
    return {
        "id": "demo",
        "year": "P4",
        "type": kind,
        "title": "Démo",
        "instructions": "Fais le jeu.",
        "workedExample": "Un exemple.",
        "completionMessage": "Bravo !",
        "story": {"intro": "Je pars.", "ending": "Je rentre."},
        **parts,
    }


def feedback(name: str) -> dict[str, str]:
    return {"correctFeedback": f"Oui {name}.", "retryFeedback": f"Non {name}."}


def question(name: str, prompt: str = "") -> dict[str, Any]:
    return {
        "prompt": prompt or f"Question {name} ?",
        "choices": [f"un {name}", f"deux {name}"],
        **feedback(name),
    }


def tap(**parts: Any) -> dict[str, Any]:
    questions = [question("A") | {"variations": [question("B")]}, question("C")]
    return frame("tap-to-choose", questions=questions, **parts)


def matching(**parts: Any) -> dict[str, Any]:
    def pair(name: str) -> dict[str, str]:
        return {"left": f"gauche {name}", "right": f"droite {name}", **feedback(name)}

    return frame("matching", pairs=[pair("A")], pairVariations=[[pair("B")]], **parts)


def sorting(**parts: Any) -> dict[str, Any]:
    def card(name: str) -> dict[str, str]:
        return {"text": f"carte {name}", **feedback(name)}

    return frame(
        "sorting",
        baskets=[{"label": "Panier rouge"}, {"label": "Panier bleu"}],
        items=[card("A")],
        itemVariations=[[card("B")]],
        **parts,
    )


def recorded(draft: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """The game with every text recorded, as a P3 run leaves it, and its approved clips."""
    bound = copy.deepcopy(draft) | {"year": "P3"}
    approved = game_clips.bind(bound, {})
    return bound | {"year": draft["year"]}, approved


def members(game: dict[str, Any], group: str) -> list[tuple[dict[str, Any], str]]:
    """Where the texts of one group are, as (part of the definition, role)."""
    if group == "choices":
        return [(game["questions"][0], role) for role in ("choice-1", "choice-2")]
    if group == "tiles":
        pairs = [game["pairs"], *game["pairVariations"]]
        return [(pair, side) for row in pairs for pair in row for side in ("left", "right")]
    if group == "cards":
        return [(item, "text") for row in [game["items"], *game["itemVariations"]] for item in row]
    return [(basket, "label") for basket in game["baskets"]]


def unname(part: dict[str, Any], role: str) -> str:
    """Take a clip out of a definition; returns its key."""
    key: str = part["presentation"].pop(role)["clip"]
    return key


def singles(game: dict[str, Any]) -> list[tuple[dict[str, Any], str]]:
    """Texts that stand alone, as (part of the definition, role)."""
    form = game["questions"][0]
    roles = ("prompt", "correctFeedback", "retryFeedback")
    return [*((form, role) for role in roles), (game, "completionMessage")]


class GroupRowsTest(unittest.TestCase):
    def test_each_row_of_the_rule_for_each_group(self) -> None:
        groups = (
            ("choices", tap),
            ("tiles", matching),
            ("cards", sorting),
            ("baskets", sorting),
        )
        for group, build in groups:
            full, approved = recorded(build())
            with self.subTest(group=group, row="all named"):
                self.assertEqual([], clip_rule.clip_faults(full, approved, set(approved)))

            with self.subTest(group=group, row="one unnamed, though approved"):
                game = copy.deepcopy(full)
                unname(*members(game, group)[-1])
                faults = clip_rule.clip_faults(game, approved, set(approved))
                self.assertEqual(1, len(faults), faults)
                self.assertIn("its approved clip is not named", faults[0])

            with self.subTest(group=group, row="one unnamed and not approved"):
                game, manifest = copy.deepcopy(full), dict(approved)
                del manifest[unname(*members(game, group)[-1])]
                faults = clip_rule.clip_faults(game, manifest, set(manifest))
                self.assertEqual(len(members(game, group)) - 1, len(faults), faults)
                for fault in faults:
                    self.assertIn(f"other {group} have no clip; voice all or none", fault)

            with self.subTest(group=group, row="all silent, one text not approved"):
                game, manifest = copy.deepcopy(full), dict(approved)
                keys = [unname(*member) for member in members(game, group)]
                del manifest[keys[-1]]
                self.assertEqual([], clip_rule.clip_faults(game, manifest, set(manifest)))

            with self.subTest(group=group, row="all silent, all approved"):
                game = copy.deepcopy(full)
                for member in members(game, group):
                    unname(*member)
                faults = clip_rule.clip_faults(game, approved, set(approved))
                self.assertEqual(len(members(game, group)), len(faults), faults)
                for fault in faults:
                    self.assertIn("its approved clip is not named", fault)

    def test_a_single_text_must_name_its_own_approved_clip(self) -> None:
        full, approved = recorded(tap())
        for number, (_, name) in enumerate(singles(full)):
            game = copy.deepcopy(full)
            part, role = singles(game)[number]
            key = unname(part, role)
            with self.subTest(text=name, approved=True):
                faults = clip_rule.clip_faults(game, approved, set(approved))
                self.assertEqual(1, len(faults), faults)
                self.assertIn(f"{role} ", faults[0])
                self.assertIn("its approved clip is not named", faults[0])
            with self.subTest(text=name, approved=False):
                manifest = {k: text for k, text in approved.items() if k != key}
                self.assertEqual([], clip_rule.clip_faults(game, manifest, set(manifest)))

    def test_misspelled_choices_are_always_silent(self) -> None:
        draft = tap()
        draft["questions"][0]["prompt"] = "Quelle phrase est bien écrite ?"
        full, approved = recorded(draft)
        faults = clip_rule.clip_faults(full, approved, set(approved))
        self.assertEqual(2, len(faults), faults)
        for fault in faults:
            self.assertIn("a misspelled choice has clip", fault)
        for member in members(full, "choices"):
            unname(*member)
        self.assertEqual([], clip_rule.clip_faults(full, approved, set(approved)))


class NamedClipTest(unittest.TestCase):
    def test_a_clip_of_a_game_with_a_longer_id_is_not_its_own(self) -> None:
        # « les-mots » starts the ID of the bundled game « les-mots-de-meme-sens ».
        other = {"game-les-mots-de-meme-sens-clip-a": "Bravo !"}
        game = tap(id="les-mots")
        self.assertEqual([], clip_rule.clip_faults(game, other, set(other)))
        own = {"game-les-mots-clip-a": "Bravo !"}
        self.assertEqual(1, len(clip_rule.clip_faults(game, own, set(own))))

    def test_a_named_clip_must_be_approved_for_its_words_and_bundled(self) -> None:
        full, approved = recorded(tap())
        key = full["questions"][0]["presentation"]["prompt"]["clip"]
        without = {k: text for k, text in approved.items() if k != key}
        cases = (
            ("not approved", without, set(approved), f"{key} is not approved for this text"),
            (
                "other words",
                approved | {key: "Avant."},
                set(approved),
                f"{key} is not approved for this text",
            ),
            ("not bundled", approved, set(without), f"{key}.mp3 is not bundled"),
        )
        for case, manifest, bundled, expected in cases:
            with self.subTest(case=case):
                faults = clip_rule.clip_faults(full, manifest, bundled)
                self.assertEqual(1, len(faults), faults)
                self.assertTrue(faults[0].startswith("form 1a prompt "), faults[0])
                self.assertTrue(faults[0].endswith(expected), faults[0])


class ByNameTest(unittest.TestCase):
    FIXED = (
        ("title", "title"),
        ("instructions", "instructions"),
        ("workedExample", "worked-example"),
        ("intro", "story-intro"),
        ("ending", "story-ending"),
    )

    def test_a_changed_text_is_silent_and_an_unchanged_one_must_be_bundled(self) -> None:
        full, approved = recorded(tap())
        for field, name in self.FIXED:
            key = f"game-demo-{name}"
            with self.subTest(text=name, changed=False):
                faults = clip_rule.clip_faults(full, approved, set(approved) - {key})
                self.assertEqual([f"{key}.mp3 is not bundled"], faults)
            with self.subTest(text=name, changed=True):
                game = copy.deepcopy(full)
                (game["story"] if field in game["story"] else game)[field] = "Autre chose."
                self.assertEqual([], clip_rule.clip_faults(game, approved, set(approved) - {key}))

    def test_a_worked_example_recorded_under_another_key_must_be_named(self) -> None:
        full, approved = recorded(tap())
        full["workedExample"] = full["questions"][0]["correctFeedback"]
        faults = clip_rule.clip_faults(full, approved, set(approved))
        self.assertEqual(
            ["workedExample 'Oui A.': its approved clip is not named"],
            faults,
        )


class AudioBasedTest(unittest.TestCase):
    def test_every_form_needs_a_complete_voiced_group(self) -> None:
        spelling = tap()
        spelling["questions"][1]["prompt"] = "Quelle phrase est juste ?"
        cases = (
            (
                "tap",
                tap(),
                [f"form {name} (prompt or choices)" for name in ("1a", "1b", "2a")],
            ),
            (
                "misspelled",
                spelling,
                ["form 1a (prompt or choices)", "form 1b (prompt or choices)", "form 2a (prompt)"],
            ),
            ("matching", matching(), ["every board (tiles)"]),
            ("sorting", sorting(), ["every board (cards)"]),
        )
        for case, draft, forms in cases:
            game = draft | {"audioBased": True}
            with self.subTest(case=case, by="check"):
                self.assertEqual(
                    [
                        f"{form}: an audio-based game needs a complete voiced group here"
                        for form in forms
                    ],
                    clip_rule.clip_faults(game, {}, set()),
                )
            with self.subTest(case=case, by="bind"):
                with self.assertRaises(DataError) as raised:
                    game_clips.bind(game, {})
                self.assertTrue(str(raised.exception).endswith(f", in {', '.join(forms)}"))

    def test_feedback_and_basket_labels_are_not_sound_to_answer_with(self) -> None:
        cases: tuple[tuple[str, dict[str, Any], tuple[str, ...], list[str]], ...] = (
            (
                "tap",
                tap(audioBased=True),
                ("Question", "un ", "deux "),
                [f"form {name} (prompt or choices)" for name in ("1a", "1b", "2a")],
            ),
            ("sorting", sorting(audioBased=True), ("carte ",), ["every board (cards)"]),
        )
        for case, draft, answers, forms in cases:
            with self.subTest(case=case):
                full, approved = recorded(draft)
                gone = {key for key, text in approved.items() if text.startswith(answers)}
                manifest = {key: text for key, text in approved.items() if key not in gone}
                for part, _ in clip_rule.spoken_parts(full, ()):
                    for role, entry in list(part["presentation"].items()):
                        if entry["clip"] in gone:
                            unname(part, role)
                self.assertEqual(
                    [
                        f"{form}: an audio-based game needs a complete voiced group here"
                        for form in forms
                    ],
                    clip_rule.clip_faults(full, manifest, set(manifest)),
                )


if __name__ == "__main__":
    unittest.main()
