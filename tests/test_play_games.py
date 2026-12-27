"""The game player's pure logic: arguments, forms, scores and results, with no device."""

import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from app_registry import registry  # noqa: E402
from installed_app import InstalledApp, spaced  # noqa: E402
from play_games import (  # noqa: E402
    ClipBook,
    Focus,
    FormId,
    FormTracker,
    GameAborted,
    GameResult,
    Options,
    Player,
    Report,
    RoundResult,
    Snap,
    board_sets,
    choices_shown,
    delay_problem,
    delayed_speakers,
    expected_score,
    form_counts,
    hint_cut,
    lines_after,
    max_rounds,
    maximum_score,
    package_for,
    pair_wrong_tries,
    parse_args,
    parse_form,
    parse_volume,
    plain,
    proves_clip,
    question_forms,
    questions_shown,
    resolve_game_path,
    series_title,
    sets_shown,
    silent_texts,
    slot_points,
    told_apart_by_picture,
    unlock_wait,
    validate_requests,
)

PETITS_PAS = registry().app("petits-pas")


def choice_game() -> dict[str, Any]:
    def form(prompt: str, answer: str, picture: str | None = None) -> dict[str, Any]:
        made: dict[str, Any] = {
            "prompt": prompt,
            "visualRows": ["★ ★"],
            "choices": ["1", "2", "3"],
            "answer": answer,
        }
        if picture:
            made["picture"] = {"art": "x/y", "description": picture}
        return made

    first = form("Combien ?", "1")
    first["variations"] = [form("Combien ?", "2", "Deux pommes"), form("Et ici ?", "3")]
    return {"id": "g", "type": "tap-to-choose", "year": "P1", "questions": [first, form("Q2", "1")]}


def matching_game() -> dict[str, Any]:
    return {
        "id": "m",
        "type": "matching",
        "year": "P3",
        "pairs": [{"left": "a", "right": "b"}, {"left": "c", "right": "d"}],
        "pairVariations": [
            [{"left": "e", "right": "f"}, {"left": "g", "right": "h"}],
            {"pairs": [{"left": "i", "right": "j"}, {"left": "k", "right": "l"}]},
        ],
    }


def sorting_game() -> dict[str, Any]:
    items = [
        {"text": "1", "basket": "petit"},
        {"text": "9", "basket": "grand"},
    ]
    swapped = [
        {"text": "1", "basket": "grand"},
        {"text": "9", "basket": "petit"},
    ]
    return {
        "id": "s",
        "type": "sorting",
        "year": "P1",
        "baskets": [{"label": "petit"}, {"label": "grand"}],
        "items": items,
        "itemVariations": [swapped, {"items": [{"text": "5", "basket": "petit"}]}],
    }


class FormTest(unittest.TestCase):
    def test_a_form_is_a_question_and_a_letter(self) -> None:
        self.assertEqual(FormId(3, 1), parse_form("3b"))
        self.assertEqual("12e", parse_form(" 12e ").label)

    def test_a_board_set_is_a_bare_letter(self) -> None:
        self.assertEqual(FormId(0, 2), parse_form("c"))
        self.assertEqual("c", FormId(0, 2).label)

    def test_malformed_forms_are_refused(self) -> None:
        for text in ("", "3", "3f", "0a", "b3", "3bb", "-1a"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_form(text)


class ArgumentsTest(unittest.TestCase):
    def test_defaults(self) -> None:
        options = parse_args(["--evidence", "out", "a", "b.json"])
        self.assertEqual(("a", "b.json"), options.games)
        self.assertEqual(Path("out"), options.evidence)
        self.assertEqual("coverage", options.build)
        self.assertFalse(options.silent)
        self.assertEqual(frozenset(), options.questions)
        self.assertIsNone(options.rounds)

    def test_questions_forms_and_rounds(self) -> None:
        options = parse_args(
            [
                "--app",
                "petits-pas",
                "--evidence",
                "out",
                "--questions",
                "7,3",
                "--forms",
                "3b,7a",
                "--rounds",
                "5",
                "--silent",
                "--package",
                "x.y",
                "game",
            ]
        )
        self.assertEqual("petits-pas", options.app)
        self.assertEqual(frozenset({3, 7}), options.questions)
        self.assertEqual(frozenset({FormId(3, 1), FormId(7, 0)}), options.forms)
        self.assertEqual(5, options.rounds)
        self.assertTrue(options.silent)
        self.assertEqual("x.y", options.package)

    def test_bad_arguments_exit(self) -> None:
        bad = (
            ["game"],
            ["--evidence", "out"],
            ["--evidence", "out", "--questions", "0", "game"],
            ["--evidence", "out", "--questions", "x", "game"],
            ["--evidence", "out", "--forms", "3z", "game"],
            ["--evidence", "out", "--rounds", "0", "game"],
            ["--evidence", "out", "--build", "release", "game"],
        )
        for argv in bad:
            with self.subTest(argv=argv), self.assertRaises(SystemExit):
                parse_args(argv)

    def test_package_is_the_coverage_build_unless_told_otherwise(self) -> None:
        self.assertEqual(
            f"{PETITS_PAS.application_id}.coverage", package_for(PETITS_PAS, "coverage", None)
        )
        self.assertEqual(
            f"{PETITS_PAS.application_id}.preview", package_for(PETITS_PAS, "preview", None)
        )
        self.assertEqual("my.pkg", package_for(PETITS_PAS, "preview", "my.pkg"))

    def test_rounds_default_to_one_or_enough_for_requested_forms(self) -> None:
        base = Options("petits-pas", Path("out"), ("g",))
        self.assertEqual(1, max_rounds(base))
        self.assertEqual(
            30,
            max_rounds(Options("petits-pas", Path("out"), ("g",), forms=frozenset({FormId(1, 1)}))),
        )
        self.assertEqual(4, max_rounds(Options("petits-pas", Path("out"), ("g",), rounds=4)))

    def test_a_game_is_a_bundled_id_or_a_path(self) -> None:
        bundled = Path("assets/games")
        self.assertEqual(bundled / "heure-1.json", resolve_game_path("heure-1", bundled))
        self.assertEqual(Path("x/draft.json"), resolve_game_path("x/draft.json", bundled))
        with tempfile.TemporaryDirectory() as folder:
            plain_file = Path(folder) / "draft"
            plain_file.write_text("{}")
            self.assertEqual(plain_file, resolve_game_path(str(plain_file), bundled))

    def test_the_speaker_wait_is_off_unless_asked(self) -> None:
        self.assertFalse(parse_args(["--evidence", "out", "g"]).speaker_wait)
        self.assertTrue(parse_args(["--evidence", "out", "--speaker-wait", "g"]).speaker_wait)


class FormsOfAGameTest(unittest.TestCase):
    def test_counts_forms_per_question(self) -> None:
        self.assertEqual({1: 3, 2: 1}, form_counts(choice_game()))
        self.assertEqual(3, len(question_forms(choice_game(), 1)))

    def test_board_games_have_one_slot_with_a_form_per_set(self) -> None:
        self.assertEqual({0: 3}, form_counts(matching_game()))
        self.assertEqual({0: 3}, form_counts(sorting_game()))
        self.assertEqual("e", board_sets(matching_game())[1][0]["left"])
        self.assertEqual("i", board_sets(matching_game())[2][0]["left"])
        self.assertEqual("5", board_sets(sorting_game())[2][0]["text"])

    def test_requests_the_game_cannot_satisfy_are_problems(self) -> None:
        game = choice_game()
        self.assertEqual(
            [], validate_requests(game, Focus(frozenset({1, 2}), frozenset({FormId(1, 2)})))
        )
        problems = validate_requests(
            game, Focus(frozenset({3}), frozenset({FormId(1, 3), FormId(5, 0)}))
        )
        self.assertEqual(3, len(problems))
        self.assertIn("question 3 does not exist", problems[0])
        self.assertIn("1d does not exist", problems[1])
        self.assertIn("5a", problems[2])

    def test_questions_are_unsupported_for_board_games(self) -> None:
        for game in (matching_game(), sorting_game()):
            [problem] = validate_requests(game, Focus(questions=frozenset({1})))
            self.assertIn("--questions is not supported", problem)
            self.assertEqual([], validate_requests(game, Focus(forms=frozenset({FormId(0, 2)}))))
            [other] = validate_requests(game, Focus(forms=frozenset({FormId(0, 3)})))
            self.assertIn("does not exist", other)
            [wrong] = validate_requests(game, Focus(forms=frozenset({FormId(2, 0)})))
            self.assertIn("no numbered questions", wrong)

    def test_a_set_letter_is_refused_for_a_question_game(self) -> None:
        [problem] = validate_requests(choice_game(), Focus(forms=frozenset({FormId(0, 0)})))
        self.assertIn("write the question number", problem)

    def test_an_unknown_game_type_is_refused(self) -> None:
        [problem] = validate_requests({"type": "memory"}, Focus())
        self.assertIn("memory", problem)


class FocusTest(unittest.TestCase):
    def test_everything_is_thorough_without_a_focus(self) -> None:
        focus = Focus()
        self.assertFalse(focus.subset)
        self.assertTrue(focus.thorough(4, 2))

    def test_only_named_questions_and_forms_are_thorough(self) -> None:
        focus = Focus(frozenset({3}), frozenset({FormId(7, 1)}))
        self.assertTrue(focus.subset)
        self.assertTrue(focus.thorough(3, 0))
        self.assertTrue(focus.thorough(3, 2))
        self.assertTrue(focus.thorough(7, 1))
        self.assertFalse(focus.thorough(7, 0))
        self.assertFalse(focus.thorough(1, 0))

    def test_a_board_set_is_thorough_when_its_letter_was_asked(self) -> None:
        focus = Focus(forms=frozenset({FormId(0, 1)}))
        self.assertTrue(focus.thorough(0, 1))
        self.assertFalse(focus.thorough(0, 0))


class TrackerTest(unittest.TestCase):
    def test_rounds_continue_until_every_requested_form_was_seen(self) -> None:
        tracker = FormTracker(frozenset({FormId(3, 1), FormId(7, 0)}))
        self.assertTrue(tracker.another_round(0, 10))
        tracker.record([FormId(3, 0), FormId(7, 0)])
        self.assertEqual([FormId(3, 1)], tracker.missing())
        self.assertTrue(tracker.another_round(1, 10))
        tracker.record([FormId(3, 1)])
        self.assertEqual([], tracker.missing())
        self.assertFalse(tracker.another_round(2, 10))

    def test_rounds_stop_at_the_limit_with_forms_missing(self) -> None:
        tracker = FormTracker(frozenset({FormId(1, 4)}))
        self.assertTrue(tracker.another_round(9, 10))
        self.assertFalse(tracker.another_round(10, 10))
        self.assertEqual([FormId(1, 4)], tracker.missing())

    def test_without_requests_it_plays_the_rounds_asked_for(self) -> None:
        tracker = FormTracker(frozenset())
        self.assertTrue(tracker.another_round(1, 3))
        self.assertFalse(tracker.another_round(3, 3))
        self.assertFalse(tracker.another_round(1, 1))


class ScoreTest(unittest.TestCase):
    def test_points_by_wrong_tries(self) -> None:
        self.assertEqual([2, 1, 0, 0], [slot_points(tries) for tries in range(4)])

    def test_expected_score_of_a_round(self) -> None:
        self.assertEqual(6, expected_score([1, 1, 1, 1, 1, 1]))
        self.assertEqual(10, expected_score([1, 0, 1, 0, 0, 0]))
        self.assertEqual(12, expected_score([0] * 6))
        self.assertEqual(12, maximum_score(6))

    def test_only_a_pair_with_another_left_can_be_got_wrong(self) -> None:
        self.assertEqual([1, 1, 0], [pair_wrong_tries(k, 3, True) for k in (1, 2, 3)])
        self.assertEqual([0, 0, 0], [pair_wrong_tries(k, 3, False) for k in (1, 2, 3)])
        self.assertEqual(4, expected_score([pair_wrong_tries(k, 3, True) for k in (1, 2, 3)]))


class SpeakerTest(unittest.TestCase):
    def test_p1_and_p2_read_by_themselves_later_years_wait(self) -> None:
        self.assertEqual(
            [False, False, True, True], [delayed_speakers(y) for y in ("P1", "P2", "P3", "P6")]
        )

    def test_a_p3_speaker_enabled_at_once_is_a_problem(self) -> None:
        self.assertIn("expected a 15 s wait", delay_problem(True, True, 2) or "")
        self.assertIsNone(delay_problem(True, False, 2))
        self.assertIsNone(delay_problem(True, True, 12))
        self.assertIsNone(delay_problem(False, True, 1))

    def test_a_dimmed_speaker_is_not_read_before_its_wait_can_be_over(self) -> None:
        self.assertEqual(12.0, unlock_wait(100.0, 103.0))
        self.assertEqual(0.0, unlock_wait(100.0, 115.0))
        self.assertEqual(0.0, unlock_wait(100.0, 140.0))
        self.assertEqual(0.0, unlock_wait(None, 140.0))

    def test_a_hint_under_the_bar_is_cut(self) -> None:
        self.assertTrue(hint_cut(1120, 1115))
        self.assertFalse(hint_cut(1115, 1115))

    def test_volume_comes_from_the_media_session(self) -> None:
        self.assertEqual(0, parse_volume("[v] volume is 0 in range [0..15]\n"))
        self.assertEqual(7, parse_volume("volume is 7 in range [0..15]"))
        self.assertIsNone(parse_volume("no media session"))

    def test_a_clip_proves_only_its_own_text(self) -> None:
        self.assertTrue(proves_clip("Bravo\u202f!", ["Bravo !"]))
        self.assertTrue(proves_clip("Bravo", ["Bravo", "Bravo"]))
        self.assertFalse(proves_clip("Bravo", ["Bien"]))
        self.assertFalse(proves_clip("Bravo", ["Bravo", "Bien"]))
        self.assertFalse(proves_clip("Bravo", []))

    def test_a_text_without_a_clip_is_exempt_only_when_listed(self) -> None:
        listed = ["Il était une fois", "Bravo\u202f!"]
        self.assertTrue(ClipBook.exempt("Bravo !", listed))
        self.assertTrue(ClipBook.exempt("Il était une fois", listed))
        self.assertFalse(ClipBook.exempt("Compte les étoiles.", listed))
        self.assertFalse(ClipBook.exempt("Compte", []))

    def test_a_clip_is_expected_only_where_the_definition_names_one(self) -> None:
        book = ClipBook({"number-8": "8", "q-8": "8", "q-prompt": "Combien ?"})
        shown = {"presentation": {"choice-1": {"clip": "q-8"}, "prompt": {"clip": "q-prompt"}}}
        bare: dict[str, Any] = {"prompt": "Combien ?"}
        self.assertEqual({"8", "Combien ?"}, book.presented(shown))
        self.assertEqual(set(), book.presented(bare))
        self.assertEqual(set(), book.presented({"presentation": {"prompt": {"clip": "gone"}}}))
        self.assertEqual(
            {"8"},
            book.presented({"presentation": {"x": {"symbol": "game"}}}, shown) - {"Combien ?"},
        )

    def test_the_clip_book_knows_texts_and_unknown_keys(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            manifest = Path(folder) / "manifest.json"
            manifest.write_text(
                json.dumps({"clips": {"play": {"text": "Jouer"}, "ok": {"text": "Oui\u00a0!"}}}),
                encoding="utf-8",
            )
            book = ClipBook.load(manifest)
        self.assertTrue(book.has("Jouer"))
        self.assertTrue(book.has("Oui !"))
        self.assertFalse(book.has("Non"))
        self.assertEqual(["Jouer", "mystery"], book.heard(["play", "mystery"]))


class FeedbackTest(unittest.TestCase):
    """The 🔊 of the message after a choice never waits."""

    def player(self) -> Player:
        options = Options(app="petits-pas", evidence=Path("unused"), games=("g",))
        player = Player(options, PETITS_PAS, "p", InstalledApp(PETITS_PAS, "p"))
        player.game = {"id": "g", "year": "P3"}
        player.book = ClipBook({"right": "Oui !"})
        player.scope = {"Oui !"}
        return player

    def test_a_feedback_speaker_that_waits_is_a_problem(self) -> None:
        player = self.player()

        def screen(enabled: str) -> Snap:
            label = player.ui.text("listen_to", "Oui !")
            node = {"content-desc": label, "enabled": enabled, "bounds": "[0,0][2,2]"}
            return Snap([ET.Element("node", node)], set(), set(), 100, 0.0)

        with mock.patch.object(player, "look", return_value=screen("true")):
            player.wait_for_speaker("Oui !", "q", screen("false"), None, False, at_once=True)
        self.assertEqual(1, len(player.result.problems))
        self.assertIn("waited", player.result.problems[0])

    def test_a_title_without_a_recording_is_listed_and_shows_no_speaker(self) -> None:
        player = self.player()
        player.game = {**choice_game(), "id": "no-such-game", "title": "Leçon"}
        player.use()

        def hear(*descriptions: str) -> None:
            nodes = [
                ET.Element(
                    "node", {"content-desc": text, "enabled": "true", "bounds": "[0,0][2,2]"}
                )
                for text in descriptions
            ]
            snap = Snap(nodes, {"Leçon"}, set(descriptions), 100, 0.0)
            player.tap_and_hear(["Leçon"], "catalogue", snap)

        hear()
        self.assertEqual([], player.result.problems)
        self.assertEqual(["Leçon"], player.result.exempt_texts)
        hear(player.ui.text("listen_to", "Leçon"))
        self.assertIn("a 🔊 for the silent text", player.result.problems[0])

    def test_the_picture_on_the_screen_decides_between_equal_words(self) -> None:
        player = self.player()

        def form(art: str) -> dict[str, Any]:
            words = {"prompt": "Quel mot ?", "choices": ["b", "d", "p"], "answer": "b"}
            return {**words, "picture": {"art": art, "description": "L’image"}}

        player.game = {
            "type": "tap-to-choose",
            "questions": [{**form("x/a"), "variations": [form("x/b")]}],
        }
        node = ET.Element("node", {"content-desc": "L’image", "bounds": "[1,2][3,4]"})
        snap = Snap([node], set(), {"L’image"}, 100, 0.0)
        both = [(1, 0), (1, 1)]
        for output, expected in (("1\n", [(1, 1)]), ("none\n", both)):
            done = subprocess.CompletedProcess([], 0, stdout=output, stderr="")
            with (
                self.subTest(output=output),
                mock.patch("play_games.screencap", return_value=b""),
                mock.patch("play_games.subprocess.run", return_value=done) as run,
            ):
                self.assertEqual(expected, player.by_picture(both, snap))
                self.assertIn("1,2,3,4", run.call_args.args[0])
        node.set("bounds", "[1,2][1,2]")
        self.assertEqual(both, player.by_picture(both, snap))
        node.set("bounds", "[1,2][3,4]")
        failed = subprocess.CompletedProcess([], 1, stdout="", stderr="no uv")
        with (
            mock.patch("play_games.screencap", return_value=b""),
            mock.patch("play_games.subprocess.run", return_value=failed),
            self.assertRaisesRegex(GameAborted, "no uv"),
        ):
            player.by_picture(both, snap)


class LogTest(unittest.TestCase):
    def test_only_lines_after_the_last_one_read_are_new(self) -> None:
        self.assertEqual(lines_after(["a", "b", "c"], "b"), ["c"])
        self.assertEqual(lines_after(["a", "b"], "b"), [])
        self.assertEqual(lines_after(["a", "b"], None), ["a", "b"])

    def test_a_log_that_rolled_over_hides_nothing(self) -> None:
        self.assertEqual(lines_after(["x", "Could not play"], "gone"), ["x", "Could not play"])


class ScreenMatchingTest(unittest.TestCase):
    def test_markers_are_stripped_from_tiles(self) -> None:
        self.assertEqual("content", plain("● content"))
        self.assertEqual("2", plain("✓ 2"))
        self.assertEqual("a b", plain("a\u00a0b"))

    def test_a_form_is_told_apart_by_its_picture(self) -> None:
        forms = question_forms(choice_game(), 1)
        labels = {"Combien ?", "1", "2", "3", "★ ★"}
        self.assertEqual([0], choices_shown(forms, labels, set()))
        both = choices_shown(forms[:2], labels, {"Deux pommes"})
        self.assertEqual([0, 1], both)

    def test_a_form_needs_all_its_choices_on_screen(self) -> None:
        forms = question_forms(choice_game(), 1)
        self.assertEqual([], choices_shown(forms, {"Combien ?", "1", "2"}, set()))
        self.assertEqual([2], choices_shown(forms, {"Et ici ?", "1", "2", "3", "★ ★"}, set()))

    def test_every_bundled_tap_game_form_is_found_by_its_own_screen(self) -> None:
        games = sorted((PETITS_PAS.assets / "games").glob("*.json"))
        checked = 0
        for path in games:
            game = json.loads(path.read_text(encoding="utf-8"))
            if game.get("type") != "tap-to-choose":
                continue
            for number in range(1, len(game["questions"]) + 1):
                forms = question_forms(game, number)
                for index, form in enumerate(forms):
                    labels = {
                        spaced(t) for t in (form["prompt"], *form["choices"], *form["visualRows"])
                    }
                    picture = form.get("picture")
                    descriptions = {spaced(picture["description"])} if picture else set()
                    with self.subTest(game=game["id"], form=FormId(number, index).label):
                        self.assertIn(index, choices_shown(forms, labels, descriptions))
                        checked += 1
        self.assertGreater(checked, 0)

    def test_a_shuffled_question_is_told_apart_from_all_the_others(self) -> None:
        checked = 0
        for path in sorted((PETITS_PAS.assets / "games").glob("*.json")):
            game = json.loads(path.read_text(encoding="utf-8"))
            if game.get("questionOrder") != "shuffled" or game["type"] != "tap-to-choose":
                continue
            numbers = range(1, len(game["questions"]) + 1)
            for number in numbers:
                for index, form in enumerate(question_forms(game, number)):
                    labels = {
                        spaced(t) for t in (form["prompt"], *form["choices"], *form["visualRows"])
                    }
                    picture = form.get("picture")
                    descriptions = {spaced(picture["description"])} if picture else set()
                    found = questions_shown(game, numbers, labels, descriptions)
                    with self.subTest(game=game["id"], form=FormId(number, index).label):
                        self.assertEqual({number}, {question for question, _ in found})
                        checked += 1
        self.assertGreater(checked, 0)

    def test_forms_that_differ_only_in_their_picture_are_told_apart_by_it(self) -> None:
        def form(art: str, description: str = "L’image du mot à trouver.") -> dict[str, Any]:
            return {
                "prompt": "Quelle lettre ?",
                "visualRows": [],
                "choices": ["b", "d", "p"],
                "answer": "b",
                "picture": {"art": art, "description": description},
            }

        def pictures(*forms: dict[str, Any]) -> list[str]:
            game = {"type": "tap-to-choose", "questions": [{**forms[0], "variations": forms[1:]}]}
            return told_apart_by_picture(game, [(1, index) for index in range(len(forms))])

        self.assertEqual(["x/a", "x/b"], pictures(form("x/a"), form("x/b")))
        self.assertEqual([], pictures(form("x/a")))
        self.assertEqual([], pictures(form("x/a"), form("x/a")))
        self.assertEqual([], pictures(form("x/a"), form("x/b", "Une balle.")))
        self.assertEqual([], pictures(form("x/a"), {**form("x/b"), "choices": ["b", "d", "t"]}))

    def test_choices_are_silent_on_purpose_only_all_together(self) -> None:
        game = choice_game()
        form = question_forms(game, 1)[0]
        self.assertEqual(["1", "2", "3"], silent_texts(game, form))
        form["presentation"] = {"prompt": {"clip": "p"}}
        self.assertEqual(["1", "2", "3"], silent_texts(game, form))
        form["presentation"]["choice-2"] = {"clip": "c"}
        self.assertEqual([], silent_texts(game, form))

    def test_tiles_are_silent_on_purpose_only_in_the_whole_game(self) -> None:
        game = matching_game()
        self.assertEqual(["a", "b"], silent_texts(game, game["pairs"][0]))
        game["pairVariations"][0][1]["presentation"] = {"right": {"clip": "h"}}
        self.assertEqual([], silent_texts(game, game["pairs"][0]))

    def test_a_sorting_card_is_never_silent_on_purpose(self) -> None:
        game = sorting_game()
        self.assertEqual([], silent_texts(game, game["items"][0]))

    def test_a_matching_board_is_the_set_whose_words_are_shown(self) -> None:
        game = matching_game()
        self.assertEqual([1], sets_shown(game, {"e", "f", "g", "h", "Jouer"}))
        self.assertEqual([0, 1], sets_shown(game, set("abcdefgh")))
        self.assertEqual([], sets_shown(game, {"a", "b", "c"}))

    def test_equal_boards_count_once_but_different_baskets_do_not(self) -> None:
        game = sorting_game()
        self.assertEqual([0, 1, 2], sets_shown(game, {"1", "9", "5"}))
        game["itemVariations"] = [list(game["items"])]
        self.assertEqual([0], sets_shown(game, {"1", "9"}))

    def test_every_bundled_board_game_has_a_set_found_on_its_own_screen(self) -> None:
        for path in sorted((PETITS_PAS.assets / "games").glob("*.json")):
            game = json.loads(path.read_text(encoding="utf-8"))
            if game.get("type") not in ("matching", "sorting"):
                continue
            wanted = ("left", "right") if game["type"] == "matching" else ("text",)
            for index, members in enumerate(board_sets(game)):
                labels = {member[side] for member in members for side in wanted}
                with self.subTest(game=game["id"], set=index):
                    self.assertIn(index, sets_shown(game, labels))


class ResultTest(unittest.TestCase):
    def played(self) -> GameResult:
        result = GameResult("g", "tap-to-choose")
        result.rounds = [
            RoundResult(["1a", "2b", "10a"], 6, 12),
            RoundResult(["1b", "2a", "10a"], 9, 12),
        ]
        result.clips_proven = 30
        return result

    def test_forms_are_listed_in_question_order_without_repeats(self) -> None:
        self.assertEqual(["1a", "1b", "2a", "2b", "10a"], self.played().forms_seen)

    def test_the_best_round_gives_the_score(self) -> None:
        best = self.played().best
        assert best is not None
        self.assertEqual(9, best.score)
        self.assertIsNone(GameResult("empty").best)

    def test_one_line_per_game(self) -> None:
        line = self.played().line()
        self.assertTrue(line.startswith("ok"))
        self.assertIn("score 9/12", line)
        self.assertIn("clips proven 30", line)
        self.assertNotIn("\n", line)
        failed = self.played()
        failed.problems.append("something")
        self.assertTrue(failed.line().startswith("FAIL"))
        self.assertIn("problems 1", failed.line())
        self.assertIn("score -", GameResult("none").line())

    def test_result_json_names_forms_score_clips_and_problems(self) -> None:
        result = self.played()
        result.problems.append("not heard")
        self.assertEqual(
            {
                "kind": "tap-to-choose",
                "ok": False,
                "forms_seen": ["1a", "1b", "2a", "2b", "10a"],
                "score": 9,
                "maximum": 12,
                "rounds": [
                    {"forms": ["1a", "2b", "10a"], "score": 6, "maximum": 12},
                    {"forms": ["1b", "2a", "10a"], "score": 9, "maximum": 12},
                ],
                "clips_proven": 30,
                "texts_without_clip": [],
                "problems": ["not heard"],
            },
            result.to_json(),
        )

    def test_exit_code_is_nonzero_for_any_problem_or_no_game(self) -> None:
        report = Report()
        self.assertEqual(1, report.exit_code)
        report.games.append(self.played())
        self.assertEqual(0, report.exit_code)
        report.games.append(GameResult("bad", problems=["hint cut"]))
        self.assertEqual(1, report.exit_code)
        self.assertEqual({"g", "bad"}, set(report.to_json()["games"]))
        self.assertFalse(report.to_json()["ok"])


class SeriesTitleTest(unittest.TestCase):
    def test_finds_series_for_bundled_series_game_and_none_for_standalone(self) -> None:
        self.assertEqual("Masculin et féminin", series_title(PETITS_PAS, "genre-1-un-ou-une"))
        self.assertIsNone(series_title(PETITS_PAS, "compter-les-etoiles"))

    def test_returns_none_when_series_file_is_missing(self) -> None:
        self.assertIsNone(series_title(registry().app("proef-app"), "genre-1-un-ou-une"))


if __name__ == "__main__":
    unittest.main()
