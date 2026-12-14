"""The snail's optional story: an intro before play and an ending line after it (#222)."""

import copy
import json
import sys
import unittest
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import languages  # noqa: E402
from app_registry import registry  # noqa: E402
from game_format import AppVocabulary, validate_game  # noqa: E402
from jsonio import DataError, read_json  # noqa: E402
from release_snapshot import capture  # noqa: E402
from worksheet_drafts import readable_key  # noqa: E402

GAMES = REPO / "app/src/petitsPas/assets/games"
SORTING = REPO / "tests/fixtures/les-nombres-a-ranger.json"
NBSP, NNBSP = "\u00a0", "\u202f"
STORY = {
    "intro": f"Aide l’escargot à traverser la rivière{NBSP}: chaque bonne réponse pose une pierre.",
    "ending": f"Bravo, l’escargot est de l’autre côté{NNBSP}!",
}


class GameStoryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.vocabulary = AppVocabulary.for_app("petits-pas")
        # The shipped games all have a story now; these tests start from them without it.
        self.questions: dict[str, Any] = read_json(GAMES / "compter-les-etoiles.json")
        self.pairs: dict[str, Any] = read_json(GAMES / "les-mots-de-meme-sens.json")
        for game in (self.questions, self.pairs):
            game.pop("story", None)
        self.sorting: dict[str, Any] = read_json(SORTING)

    def with_story(self, game: dict[str, Any], story: Any = STORY) -> dict[str, Any]:
        return {**copy.deepcopy(game), "story": copy.deepcopy(story)}

    def test_a_story_validates_for_every_mechanic(self) -> None:
        for game in (self.questions, self.pairs, self.sorting):
            with self.subTest(type=game["type"]):
                checked = validate_game(self.with_story(game), "story", self.vocabulary)
                self.assertEqual(STORY, checked["story"])

    def test_games_without_a_story_validate_unchanged(self) -> None:
        for game in (self.questions, self.pairs, self.sorting):
            self.assertEqual(game, validate_game(copy.deepcopy(game), "plain", self.vocabulary))

    def test_each_malformed_story_is_rejected_with_its_field(self) -> None:
        cases = [
            ("le début", "story: expected a JSON object"),
            ({"intro": STORY["intro"]}, "story: missing field 'ending'"),
            ({"ending": STORY["ending"]}, "story: missing field 'intro'"),
            ({**STORY, "middle": "Encore."}, "story: unsupported field 'middle'"),
            ({**STORY, "intro": "  "}, r"story\.intro: expected nonempty text"),
            ({**STORY, "ending": 3}, r"story\.ending: expected nonempty text"),
        ]
        for story, message in cases:
            with self.subTest(story=story), self.assertRaisesRegex(DataError, message):
                validate_game(self.with_story(self.questions, story), "game", self.vocabulary)

    def test_a_story_needs_schema_2(self) -> None:
        game = self.with_story(self.questions)
        game["schemaVersion"] = 1
        for key in ("vocabularyVersion", "classification", "presentation", "picture"):
            game.pop(key, None)
        for question in game["questions"]:
            question.pop("presentation", None)
            question.pop("variations", None)
        with self.assertRaisesRegex(DataError, "unsupported field 'story'"):
            validate_game(game, "game", self.vocabulary)

    def test_story_lines_pass_the_app_typography_check(self) -> None:
        app = registry().app("petits-pas")
        self.assertIsNone(languages.typography_failure(app, self.with_story(self.questions)))
        loose = self.with_story(self.questions, {**STORY, "ending": "Bravo !"})
        failure = languages.typography_failure(app, loose)
        self.assertIsNotNone(failure)
        self.assertIn("story.ending", str(failure))

    def test_the_answer_key_shows_the_intro_first_and_the_ending_last(self) -> None:
        key = readable_key(self.with_story(self.questions)).splitlines()
        self.assertIn(f"- Story intro: {STORY['intro']}", key)
        self.assertIn(f"- Story ending: {STORY['ending']}", key)
        intro = key.index(f"- Story intro: {STORY['intro']}")
        self.assertLess(intro, key.index(f"- Instructions: {self.questions['instructions']}"))
        ending = key.index(f"- Story ending: {STORY['ending']}")
        self.assertEqual(
            key.index(f"- Completion: {self.questions['completionMessage']}") + 1, ending
        )
        self.assertNotIn("Story", readable_key(self.questions))

    def test_a_sorting_answer_key_shows_the_story(self) -> None:
        key = readable_key(self.with_story(self.sorting))
        self.assertIn(f"- Story intro: {STORY['intro']}", key)
        self.assertIn(f"- Story ending: {STORY['ending']}", key)

    def test_a_snapshot_lists_story_clips_as_optional(self) -> None:
        # A game whose story clips are not recorded yet lists them with no bytes.
        old, new = "les-mots-de-meme-sens", "les-mots-sans-voix"
        unrecorded = json.loads(json.dumps(self.with_story(self.pairs)).replace(old, new))
        assets = capture(unrecorded, self.vocabulary)["snapshot"]["assets"]
        for line in ("intro", "ending"):
            self.assertIsNone(assets[f"audio/game-les-mots-sans-voix-story-{line}.mp3"])
        # A recorded story ships its clips.
        recorded = capture(self.with_story(self.pairs), self.vocabulary)["snapshot"]["assets"]
        for line in ("intro", "ending"):
            self.assertIsInstance(
                recorded[f"audio/game-les-mots-de-meme-sens-story-{line}.mp3"], str
            )
        plain = capture(self.pairs, self.vocabulary)["snapshot"]["assets"]
        self.assertFalse(any("story" in name for name in plain))


if __name__ == "__main__":
    unittest.main()
