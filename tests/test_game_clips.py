"""Check that draft games and their recordings stay in step."""

import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(1, str(Path(__file__).resolve().parent))
import clip_rule  # noqa: E402
import game_clips  # noqa: E402
import languages  # noqa: E402
from game_format import validate_presentation  # noqa: E402
from jsonio import DataError  # noqa: E402
from test_clip_rule import matching, members, recorded, sorting, tap  # noqa: E402

GAMES = REPO / "app/src/petitsPas/assets/games"
MP3_FRAME = bytes.fromhex("fff364c4") + bytes(140)
FRENCH = languages.speech_for_app("petits-pas")


def form(prompt: str, *choices: str) -> dict[str, Any]:
    return {
        "prompt": prompt,
        "choices": list(choices),
        "correctFeedback": "Oui !",
        "retryFeedback": "Regarde encore.",
    }


def game(**parts: Any) -> dict[str, Any]:
    return {
        "id": "demo",
        "title": "Démo",
        "instructions": "Choisis.",
        "workedExample": "Un chat.",
        "completionMessage": "Bravo !",
        **parts,
    }


class BindTest(unittest.TestCase):
    def test_every_text_of_every_form_gets_a_clip_of_its_own_words(self) -> None:
        draft = game(
            story={"intro": "Je pars.", "ending": "Je rentre."},
            questions=[form("Un ou une ?", "un", "une") | {"variations": [form("Et là ?", "le")]}],
        )
        texts = game_clips.bind(draft, {})
        self.assertEqual("Je pars.", texts["game-demo-story-intro"])
        self.assertEqual("Un chat.", texts["game-demo-worked-example"])
        question = draft["questions"][0]
        for part, roles in clip_rule.spoken_parts(draft, ()):
            for role, text in roles.items():
                self.assertEqual(text, texts[part["presentation"][role]["clip"]])
        self.assertEqual({"clip"}, set(question["presentation"]["choice-2"]))
        self.assertEqual(
            {"prompt", "choice-1", "correctFeedback", "retryFeedback"},
            set(question["variations"][0]["presentation"]),
        )
        # A second run on the bound game changes nothing.
        before = json.dumps(draft)
        self.assertEqual(texts, game_clips.bind(draft, {}))
        self.assertEqual(before, json.dumps(draft))

    def test_approved_clips_and_symbols_stay_and_a_stale_clip_goes(self) -> None:
        draft = game(questions=[form("Un ou une ?", "un")])
        draft["questions"][0]["presentation"] = {
            "prompt": {"symbol": "language", "clip": "game-demo-old-prompt"},
            "choice-1": {"clip": "game-demo-choice-un"},
        }
        approved = {
            "game-demo-choice-un": "un",
            "game-demo-old-prompt": "Avant",
            "game-demo-bravo": "Bravo !",
            "game-other-oui": "Oui !",
        }
        game_clips.bind(draft, approved)
        bound = draft["questions"][0]["presentation"]
        self.assertEqual("game-demo-choice-un", bound["choice-1"]["clip"])
        self.assertEqual("language", bound["prompt"]["symbol"])
        self.assertRegex(bound["prompt"]["clip"], r"^game-demo-clip-[0-9a-f]{10}$")
        self.assertEqual("game-demo-bravo", draft["presentation"]["completionMessage"]["clip"])
        self.assertRegex(bound["correctFeedback"]["clip"], r"^game-demo-clip-")

    def test_only_the_named_forms_and_tiles_stay_silent(self) -> None:
        draft = game(questions=[form("A ?", "un") | {"variations": [form("B ?", "une")]}])
        game_clips.bind(draft, {}, {"1b"})
        self.assertIn("choice-1", draft["questions"][0]["presentation"])
        self.assertNotIn("choice-1", draft["questions"][0]["variations"][0]["presentation"])
        with self.assertRaisesRegex(DataError, "no form 2a"):
            game_clips.bind(draft, {}, {"2a"})
        feedback = {"correctFeedback": "Oui !", "retryFeedback": "Encore."}
        matching = game(pairs=[{"left": "un", "right": "chat", **feedback}])
        game_clips.bind(matching, {}, {"tiles"})
        self.assertEqual(set(feedback), set(matching["pairs"][0]["presentation"]))

    def test_the_bundled_games_keep_their_clips(self) -> None:
        clips = json.loads((GAMES.parent / "audio/manifest.json").read_text())["clips"]
        approved = {key: clip["text"] for key, clip in clips.items()}
        kinds = set()
        for path in sorted(GAMES.glob("*.json")):
            bundled, bound = (json.loads(path.read_text(encoding="utf-8")) for _ in range(2))
            if "type" not in bundled:
                continue
            kinds.add(bundled["type"])
            game_clips.bind(bound, approved)
            for (old, _), (new, roles) in zip(
                clip_rule.spoken_parts(bundled, ()),
                clip_rule.spoken_parts(bound, ()),
                strict=True,
            ):
                with self.subTest(game=bundled["id"], roles=roles):
                    after = new["presentation"]
                    before = old.get("presentation") or {}
                    # The app finds this clip by its name, so its entry says nothing.
                    by_name = {"clip": f"game-{bundled['id']}-worked-example"}
                    if before.get("workedExample") == by_name:
                        del before["workedExample"]
                    self.assertLessEqual(before.items(), after.items())
                    validate_presentation(after, set(after), bundled["id"], path)
        self.assertEqual({"tap-to-choose", "matching", "sorting"}, kinds)

    def test_the_command_lists_what_is_left_to_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "audio").mkdir()
            (folder / "audio/manifest.json").write_text(
                json.dumps({"clips": {"game-demo-title": {"text": "Démo"}}})
            )
            draft = folder / "game.json"
            draft.write_text(json.dumps(game()))
            command = ["game_clips.py", "bind", "--texts", str(folder / "texts.json"), str(draft)]
            with (
                patch.object(game_clips, "audio_dir", return_value=folder / "audio"),
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()) as errors,
            ):
                with patch.object(sys, "argv", command):
                    self.assertEqual(0, game_clips.main())
                with patch.object(sys, "argv", [*command, "--silent", "autre:1a"]):
                    self.assertEqual(1, game_clips.main())
            self.assertIn("--silent names no game given: autre", errors.getvalue())
            left = json.loads((folder / "texts.json").read_text())
            self.assertNotIn("game-demo-title", left)
            self.assertIn("Bravo !", left.values())
            self.assertIn("presentation", json.loads(draft.read_text()))


def named(definition: Any, path: str = "") -> dict[str, str]:
    """Every clip a definition names: where to key."""
    if isinstance(definition, list):
        definition = {str(index): value for index, value in enumerate(definition)}
    if not isinstance(definition, dict):
        return {}
    found = {path: definition["clip"]} if "clip" in definition else {}
    for name, value in definition.items():
        found |= named(value, f"{path}.{name}")
    return found


def run_bind(
    folder: Path, draft: dict[str, Any], approved: dict[str, str], *options: str
) -> tuple[int, str, dict[str, Any] | None, dict[str, Any]]:
    """`bind` from the command line: status, output, the texts file and the game file after it."""
    (folder / "manifest.json").write_text(
        json.dumps({"clips": {key: {"text": text} for key, text in approved.items()}})
    )
    path, texts = folder / "game.json", folder / "texts.json"
    path.write_text(json.dumps(draft))
    command = ["game_clips.py", "bind", "--texts", str(texts), str(path), *options]
    output = io.StringIO()
    with (
        patch.object(game_clips, "audio_dir", return_value=folder),
        patch.object(sys, "argv", command),
        contextlib.redirect_stdout(output),
        contextlib.redirect_stderr(output),
    ):
        status = game_clips.main()
    left = json.loads(texts.read_text()) if texts.exists() else None
    return status, output.getvalue(), left, json.loads(path.read_text())


class FourthGradeBindTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def test_a_new_game_records_everything_before_p4_and_nothing_from_p4(self) -> None:
        draft = tap()
        draft["questions"][0]["presentation"] = {"prompt": {"symbol": "language"}}
        every_text = {"Démo", "Fais le jeu.", "Un exemple.", "Je pars.", "Je rentre.", "Bravo !"}
        for name in "ABC":
            every_text |= {f"Question {name} ?", f"un {name}", f"deux {name}"}
            every_text |= {f"Oui {name}.", f"Non {name}."}
        for year, expected in (("P1", every_text), ("P3", every_text), ("P4", set())):
            with self.subTest(year=year):
                status, output, left, bound = run_bind(self.folder, draft | {"year": year}, {})
                self.assertEqual(0, status, output)
                assert left is not None
                self.assertEqual(expected, set(left.values()))
                self.assertIn(f"{len(expected)} to record", output)
                self.assertEqual(
                    "language", bound["questions"][0]["presentation"]["prompt"]["symbol"]
                )
        self.assertEqual({}, left)
        self.assertEqual(draft, bound)

    def test_the_bundled_games_from_p4_stay_as_they_are(self) -> None:
        clips = json.loads((GAMES.parent / "audio/manifest.json").read_text())["clips"]
        approved = {key: clip["text"] for key, clip in clips.items()}
        bundled = {path.stem for path in (GAMES.parent / "audio").glob("*.mp3")}
        seen, silent_spellings = 0, 0
        for path in sorted(GAMES.glob("*.json")):
            original = json.loads(path.read_text(encoding="utf-8"))
            if "type" not in original or not clip_rule.from_fourth_grade(original):
                continue
            seen += 1
            with self.subTest(game=original["id"]):
                bound = copy.deepcopy(original)
                texts = game_clips.bind(bound, approved)
                self.assertEqual({}, {k: t for k, t in texts.items() if approved.get(k) != t})
                # The app finds this clip by its name, so its entry says nothing.
                expected = copy.deepcopy(original)
                by_name = {"clip": f"game-{original['id']}-worked-example"}
                if expected.get("presentation", {}).get("workedExample") == by_name:
                    del expected["presentation"]["workedExample"]
                self.assertEqual(expected, bound)
                for definition in (original, bound):
                    self.assertEqual([], clip_rule.clip_faults(definition, approved, bundled))
                for question in bound.get("questions", []):
                    for form in [question, *question.get("variations", [])]:
                        if not form["prompt"].startswith("Quelle phrase est "):
                            continue
                        if set(form["choices"]) <= set(approved.values()):
                            silent_spellings += 1
                        self.assertFalse(
                            [r for r in form["presentation"] if r.startswith("choice-")]
                        )
        self.assertGreaterEqual(seen, 6)
        # Approved recordings exist for these, and they still stay silent.
        self.assertGreater(silent_spellings, 0)

    def test_one_new_text_silences_its_whole_group_and_nothing_else(self) -> None:
        cases = (
            ("choices", tap, "choices", 0),
            ("tiles", matching, "tiles", -1),
            ("cards", sorting, "cards", -1),
            ("baskets", sorting, "baskets", 0),
        )
        for case, build, group, changed in cases:
            with self.subTest(group=case):
                full, approved = recorded(build())
                part, role = members(full, group)[changed]
                kept = copy.deepcopy(full)
                for member, name in members(kept, group):
                    del member["presentation"][name]
                if role.startswith("choice-"):
                    part["choices"][int(role[-1]) - 1] = "nouveau"
                else:
                    part[role] = "nouveau"
                status, output, left, bound = run_bind(self.folder, full, approved)
                self.assertEqual(0, status, output)
                self.assertEqual({}, left)
                self.assertEqual(named(kept), named(bound))
                self.assertEqual([], clip_rule.clip_faults(bound, approved, set(approved)))

    def test_a_changed_text_found_by_name_records_nothing(self) -> None:
        full, approved = recorded(tap())
        # Older definitions also write out the worked example's clip by name.
        full["presentation"]["workedExample"] = {"clip": "game-demo-worked-example"}
        for field in ("title", "instructions", "workedExample", "intro"):
            with self.subTest(text=field):
                game = copy.deepcopy(full)
                (game["story"] if field == "intro" else game)[field] = "Autre chose."
                status, output, left, bound = run_bind(self.folder, game, approved)
                self.assertEqual(0, status, output)
                self.assertEqual({}, left)
                self.assertEqual([], clip_rule.clip_faults(bound, approved, set(approved)))


class AudioBasedBindTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def test_only_the_named_groups_are_recorded(self) -> None:
        choices = {f"{n} {name}" for name in "ABC" for n in ("un", "deux")}
        prompts = {f"Question {name} ?" for name in "ABC"}
        cases = (
            ("choices", tap, ("choices",), choices),
            ("prompt", tap, ("prompt",), prompts),
            ("both", tap, ("prompt", "choices"), prompts | choices),
            (
                "tiles",
                matching,
                ("tiles",),
                {f"{side} {name}" for name in "AB" for side in ("gauche", "droite")},
            ),
            ("cards", sorting, ("cards",), {"carte A", "carte B"}),
        )
        # A revision: the title and one feedback text are recorded already.
        approved = {"game-demo-title": "Démo", "game-demo-old-oui": "Oui A."}
        for case, build, groups, expected in cases:
            with self.subTest(case=case):
                options = [a for group in groups for a in ("--voice", f"demo:{group}")]
                status, output, left, bound = run_bind(
                    self.folder, build(audioBased=True), approved, *options
                )
                self.assertEqual(0, status, output)
                assert left is not None
                self.assertEqual(expected, set(left.values()))
                self.assertEqual(len(expected), len(left))
                # What is named: the recordings to make and the one the definition had a use for.
                self.assertEqual(set(left) | {"game-demo-old-oui"}, set(named(bound).values()))
                manifest = approved | left
                self.assertEqual([], clip_rule.clip_faults(bound, manifest, set(manifest)))

    def test_voice_is_refused_where_it_has_no_place(self) -> None:
        only = "--voice is only for a game with audioBased, from P4"
        cases = (
            ("unmarked", tap(), "demo:choices", only),
            ("before P4", tap(audioBased=True) | {"year": "P3"}, "demo:choices", only),
            ("group", tap(audioBased=True), "demo:tiles", "no group tiles to voice"),
            ("group", matching(audioBased=True), "demo:prompt", "expected tiles"),
            ("group", sorting(audioBased=True), "demo:baskets", "expected cards"),
            ("game", tap(audioBased=True), "autre:choices", "--voice names no game given: autre"),
            ("no group", tap(audioBased=True), "demo", "--voice demo: expected a game ID"),
        )
        for case, draft, voice, message in cases:
            with self.subTest(case=case, voice=voice):
                status, output, left, after = run_bind(self.folder, draft, {}, "--voice", voice)
                self.assertEqual(1, status)
                self.assertIn(message, output)
                self.assertIsNone(left)
                self.assertEqual(draft, after)

    def test_a_silent_form_can_be_heard_through_its_prompt(self) -> None:
        status, output, left, bound = run_bind(
            self.folder,
            tap(audioBased=True),
            {},
            *("--voice", "demo:prompt", "--voice", "demo:choices", "--silent", "demo:1a"),
        )
        self.assertEqual(0, status, output)
        assert left is not None
        self.assertNotIn("un A", left.values())
        self.assertIn("un B", left.values())
        self.assertEqual([], clip_rule.clip_faults(bound, left, set(left)))

    def test_silence_that_the_check_would_refuse_is_refused(self) -> None:
        # Two forms share their choices, as « un » and « une » often do: recording one form gives
        # the other an approved clip for each choice, so nothing explains its silence.
        draft = tap(audioBased=True)
        for form in draft["questions"]:
            form["choices"] = ["un", "une"]
        status, output, left, after = run_bind(
            self.folder,
            draft,
            {},
            *("--voice", "demo:prompt", "--voice", "demo:choices", "--silent", "demo:1a"),
        )
        self.assertEqual(1, status)
        self.assertIn("form 1a choice-1 'un': its approved clip is not named", output)
        self.assertIsNone(left)
        self.assertEqual(draft, after)

    def test_a_text_recorded_for_one_group_is_named_wherever_it_shows(self) -> None:
        draft = tap(audioBased=True)
        draft["questions"][0]["correctFeedback"] = draft["questions"][0]["choices"][0]
        status, output, left, bound = run_bind(self.folder, draft, {}, "--voice", "demo:choices")
        self.assertEqual(0, status, output)
        assert left is not None
        entries = bound["questions"][0]["presentation"]
        self.assertEqual(entries["choice-1"], entries["correctFeedback"])
        self.assertEqual([], clip_rule.clip_faults(bound, left, set(left)))


class TakesTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)

    def write(
        self, name: str, clips: dict[str, tuple[str, str, str, str]], frames: int = 2
    ) -> Path:
        """A folder of clips: key to (text, hinted hearing, unhinted hearing, its language)."""
        folder = self.base / name
        folder.mkdir()
        sha = hashlib.sha256(MP3_FRAME * frames).hexdigest()
        for key in clips:
            (folder / f"{key}.mp3").write_bytes(MP3_FRAME * frames)
        contents: dict[str, dict[str, Any]] = {
            "review.json": {key: {"text": clip[0], "sha256": sha} for key, clip in clips.items()},
            "transcripts.json": {
                key: {"text": clip[1], "sha256": sha} for key, clip in clips.items()
            },
            "language-check.json": {
                key: {"transcript": clip[2], "language": clip[3], "model": "m", "sha256": sha}
                for key, clip in clips.items()
            },
        }
        for file, content in contents.items():
            (folder / file).write_text(json.dumps(content), encoding="utf-8")
        return folder

    def run_main(self, *arguments: object) -> tuple[int, str]:
        output = io.StringIO()
        with (
            patch.object(sys, "argv", ["game_clips.py", *map(str, arguments)]),
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(output),
        ):
            return game_clips.main(), output.getvalue()

    def test_doubts_lists_only_what_a_reviewer_must_judge_worst_first(self) -> None:
        folder = self.write(
            "review",
            {
                "clean": ("Le chat dort.", "le chat dort", "Le chat dort", "fr"),
                "half": ("Le chat dort.", "le rat dort", "le chat dort", "fr"),
                "foreign": ("pull", "pull", "pull", "en"),
                "ending": ("petite", "petit", "petit", "fr"),
            },
        )
        retakes = self.base / "retakes.json"
        status, output = self.run_main("doubts", "--texts", retakes, folder)
        self.assertEqual(1, status)
        self.assertEqual(
            {"foreign": "pull", "half": "Le chat dort."}, json.loads(retakes.read_text())
        )
        self.assertEqual(["foreign", "half"], [row.split()[1] for row in output.splitlines()[:-1]])
        self.assertIn("2 of 4 clips need judgment", output)
        # « petit » and « petite » sound different, but only an exact comparison sees it.
        _, output = self.run_main("doubts", "--exact", folder)
        self.assertIn("0/2 ending", output)

    def test_a_hearing_of_an_earlier_recording_does_not_count(self) -> None:
        folder = self.write("review", {"clip": ("Oui !", "oui", "oui", "fr")})
        self.assertEqual(0, self.run_main("doubts", folder)[0])
        (folder / "clip.mp3").write_bytes(MP3_FRAME * 3)
        status, output = self.run_main("doubts", folder)
        self.assertEqual(1, status)
        self.assertIn("not transcribed", output)

    def test_pick_keeps_the_best_take_of_the_current_text(self) -> None:
        good = ("Le chat dort.", "le chat dort", "le chat dort", "fr")
        first = self.write(
            "first",
            {
                "tie": good,
                "retaken": ("Le chat dort.", "le chat", "le chat", "fr"),
                "reworded": ("Avant.", "avant", "avant", "fr"),
            },
        )
        second = self.write("second", {"tie": good, "retaken": good}, frames=3)
        texts = self.base / "texts.json"
        texts.write_text(json.dumps(dict.fromkeys(("tie", "retaken", "reworded"), good[0])))
        output = self.base / "final"
        status, printed = self.run_main("pick", "--texts", texts, output, first, second)
        self.assertEqual(1, status)
        self.assertIn("No take of the current text: reworded", printed)
        self.assertEqual(MP3_FRAME * 2, (output / "tie.mp3").read_bytes())
        self.assertEqual(MP3_FRAME * 3, (output / "retaken.mp3").read_bytes())
        self.assertEqual({"tie", "retaken"}, set(json.loads((output / "review.json").read_text())))
        self.assertEqual(
            [], game_clips.doubtful(game_clips.takes(output, FRENCH).values(), exact=True)
        )
        self.assertIn(
            "choose a new folder", self.run_main("pick", "--texts", texts, output, first)[1]
        )


if __name__ == "__main__":
    unittest.main()
