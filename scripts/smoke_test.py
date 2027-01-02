#!/usr/bin/env python3
"""Exercise the installed starter APK through Android's visible controls."""

import json
import os
import sys
import time
import traceback
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app_registry import default_app_id, registry
from game_format import completion_message
from installed_app import InstalledApp, spaced

# The app under test; its controls are found by the app's own strings and its starters by its
# flavor's smoke-test.json, or by its own walk in DETAILED_WALKS below.
APP = registry().app(default_app_id())
PACKAGE = os.environ.get("APPFORKIDS_PACKAGE", APP.application_id)
DRIVER = InstalledApp(APP, PACKAGE)
UI = DRIVER.ui

# The Petits Pas walk plays these two bundled starters: a counting game and a matching game.
PETITS_PAS_STARTERS = ("compter-les-etoiles", "les-mots-de-meme-sens")


def bundled_game(game_id: str, app: Any = None) -> dict[str, Any]:
    game: dict[str, Any] = json.loads(((app or APP).assets / f"games/{game_id}.json").read_text())
    return game


def classification_label(
    game: dict[str, Any], subject: str, topic: str | None = None, app: Any = None
) -> str:
    """The label a game's own classification vocabulary gives a subject or one of its topics."""
    version = game.get("vocabularyVersion", 1)
    target = app or APP
    vocabulary = json.loads((target.assets / f"classification-v{version}.json").read_text())
    entry = vocabulary["subjects"][subject]
    return str(entry["label"] if topic is None else entry["topics"][topic])


def question_forms(game: dict[str, Any]) -> list[dict[str, Any]]:
    """Every question of a tap-to-choose game with its variations, as a round may ask them."""
    return [
        form
        for question in game["questions"]
        for form in (question, *question.get("variations", ()))
    ]


def forms_on_screen(game: dict[str, Any], labels: set[str]) -> list[dict[str, Any]]:
    """The question forms whose prompt, choices and text rows are all among the screen's labels.

    Labels are compared through spaced(), so a starter packaged with plain spaces matches the
    bundled revision's French no-break spaces."""
    return [
        form
        for form in question_forms(game)
        if spaced(form["prompt"]) in labels
        and {spaced(choice) for choice in form["choices"]} <= labels
        and all(spaced(row) in labels for row in form["visualRows"] if "★" not in row)
    ]


def shown_question(game: dict[str, Any], driver: InstalledApp = DRIVER) -> dict[str, Any]:
    """The question or variation on screen, told apart by its prompt, choices and text rows."""
    form: dict[str, Any] = driver.only_one_on_screen(
        lambda labels: forms_on_screen(game, labels), f"question of {game['id']}"
    )
    return form


def pair_sets(game: dict[str, Any]) -> list[list[dict[str, Any]]]:
    """A matching game's pairs followed by its pair variations; a round plays one set."""
    return [game["pairs"], *game.get("pairVariations", ())]


def pair_sets_on_screen(game: dict[str, Any], labels: set[str]) -> list[list[dict[str, Any]]]:
    return [
        pairs
        for pairs in pair_sets(game)
        if all(spaced(pair[side]) in labels for pair in pairs for side in ("left", "right"))
    ]


def shown_pairs(game: dict[str, Any], driver: InstalledApp = DRIVER) -> list[dict[str, Any]]:
    """The set of pairs on screen at the start of a round, told apart by its words."""
    pairs: list[dict[str, Any]] = driver.only_one_on_screen(
        lambda labels: pair_sets_on_screen(game, labels), f"set of pairs of {game['id']}"
    )
    return pairs


def answer_every_question(game: dict[str, Any], driver: InstalledApp = DRIVER) -> None:
    """Answer each question of the forms on screen right first time, then finish."""
    count = len(game["questions"])
    for number in range(1, count + 1):
        driver.visible(driver.ui.text("question_progress", number, count))
        question = shown_question(game, driver)
        driver.tap(question["answer"])
        driver.visible(question["correctFeedback"])
        driver.tap(driver.ui.text("next" if number < count else "finish"))
    driver.visible(driver.ui.text("game_over"))


def show_only(game: dict[str, Any], driver: InstalledApp = DRIVER) -> None:
    """Narrow cleared filters to the game's year, subject and first topic.

    The bundled catalogue lists more games than fit on screen, further down than the walk's
    scrolling reaches, while the starter fixture CI packages lists only the two starters."""
    [classification, *_] = game["classification"]
    subject = classification["subject"]
    driver.choose_filter(
        driver.ui.text("year_filter", driver.ui.text("all_years_short")), game["year"]
    )
    driver.choose_filter(
        driver.ui.text("subject_filter", driver.ui.text("all_subjects_short")),
        classification_label(game, subject, app=driver.app),
    )
    driver.choose_filter(
        driver.ui.text("topic_filter", driver.ui.text("all_topics_short")),
        classification_label(game, subject, classification["topics"][0], app=driver.app),
    )


def add_child(name: str, driver: InstalledApp = DRIVER) -> None:
    driver.tap(driver.ui.text("add_child"))
    driver.pass_parent_check()
    driver.enter_text(name)
    driver.tap(driver.ui.text("add"))


def look_back(
    earlier: dict[str, Any], number: int, count: int, driver: InstalledApp = DRIVER
) -> None:
    """Look at the question before this one, view only, and come back to the one in play."""
    driver.tap(driver.ui.text("previous_question"))
    driver.visible(driver.ui.text("question_progress", number - 1, count))
    driver.visible(earlier["prompt"])
    driver.visible(driver.ui.text("right_answer", earlier["answer"]))
    driver.tap(driver.ui.text("back_to_question"))
    driver.visible(driver.ui.text("question_progress", number, count))


def play_choices(game: dict[str, Any], driver: InstalledApp = DRIVER) -> None:
    """Answer each question from the bundled answers, the first one wrong once."""
    count = len(game["questions"])
    maximum, score = 2 * count, 0
    reviewed: dict[str, Any] = {}
    for number in range(1, count + 1):
        driver.visible(driver.ui.text("question_progress", number, count))
        question = shown_question(game, driver)
        # The score shows from the start of each question (#285).
        driver.described(driver.ui.quantity("question_points", 2, 2, score, maximum))
        if number == 2:
            look_back(reviewed, number, count, driver)
        won = 2
        if number == 1:
            driver.tap(
                next(choice for choice in question["choices"] if choice != question["answer"])
            )
            driver.visible(question["retryFeedback"])
            driver.described(driver.ui.quantity("question_points", 1, 1, score, maximum))
            won = 1
        driver.tap(question["answer"])
        driver.visible(question["correctFeedback"])
        score += won
        driver.described(driver.ui.quantity("points_won", won, won, score, maximum))
        reviewed = question
        driver.tap(driver.ui.text("next" if number < count else "finish"))
    driver.visible(driver.ui.text("game_over"))
    driver.visible(completion_message(game, driver.ui))


def play_pairs(game: dict[str, Any], driver: InstalledApp = DRIVER) -> None:
    """Match each pair of the set on screen, after one wrong pair and its retry hint."""
    pairs = shown_pairs(game, driver)
    maximum, score = 2 * len(pairs), 0
    driver.visible(driver.ui.text("pair_progress", 0, len(pairs)))
    driver.described(driver.ui.text("score_so_far", 0, maximum))
    driver.tap(pairs[0]["left"])
    driver.visible(driver.ui.text("chosen_word", pairs[0]["left"]))
    driver.tap(pairs[1]["right"])
    driver.visible(pairs[0]["retryFeedback"])
    driver.visible(driver.ui.text("pair_progress", 0, len(pairs)))
    driver.described(driver.ui.quantity("pair_points", 1, 1, 0, maximum))
    for matched, pair in enumerate(pairs, start=1):
        # A wrong pair keeps its left tile chosen, so the retry taps only the right one.
        if matched > 1:
            driver.tap(pair["left"])
        driver.tap(pair["right"])
        driver.visible(pair["correctFeedback"])
        driver.visible(driver.ui.text("pair_progress", matched, len(pairs)))
        won = 1 if matched == 1 else 2
        score += won
        driver.described(driver.ui.quantity("points_won", won, won, score, maximum))
    driver.tap(driver.ui.text("finish"))
    driver.visible(driver.ui.text("game_over"))
    driver.visible(completion_message(game, driver.ui))


def play_starter(driver: InstalledApp = DRIVER) -> None:
    stars, synonyms = (bundled_game(game_id, driver.app) for game_id in PETITS_PAS_STARTERS)
    driver.airplane_mode_is_on()
    driver.restart_app()
    driver.visible(driver.ui.text("who_plays"))
    driver.tap(driver.ui.text("add_child"))
    answer = driver.parent_question()
    driver.dialog_opens_ready_to_type()
    driver.dialog_in_top_half()
    driver.enter_text(str(answer + 1))
    driver.tap(driver.ui.text("check"))
    driver.answer_is_cleared()
    driver.enter_text(str(answer))
    driver.visible(str(answer), absent=(driver.ui.text("try_again"),))
    driver.tap(driver.ui.text("check"))
    driver.visible(driver.ui.text("child_name_hint"))
    driver.dialog_opens_ready_to_type()
    driver.dialog_in_top_half()
    driver.enter_text("Alice")
    driver.tap(driver.ui.text("add"))
    driver.tap(driver.ui.text("add_child"))
    driver.pass_parent_check()
    driver.enter_text("Alice")
    driver.tap(driver.ui.text("add"))
    driver.visible(driver.ui.text("child_name_duplicate"))
    driver.adb("shell", "input", "keyevent", "KEYCODE_MOVE_END")
    for _ in range(5):
        driver.adb("shell", "input", "keyevent", "KEYCODE_DEL")
    driver.enter_text("Bob")
    driver.visible("Bob", absent=(driver.ui.text("child_name_duplicate"),))
    driver.tap(driver.ui.text("add"))
    driver.tap("Alice")
    driver.visible(driver.ui.text("games"))
    driver.tap(driver.ui.text("my_carnet"))
    driver.visible(driver.ui.text("carnet_title"))
    driver.visible(driver.ui.text("carnet_empty"), absent=(stars["title"], synonyms["title"]))
    driver.tap(driver.ui.text("back_to_games"))
    driver.visible(stars["title"])
    driver.choose_filter(driver.ui.text("year_filter", driver.ui.text("all_years_short")), "P1")
    driver.choose_filter(
        driver.ui.text("subject_filter", driver.ui.text("all_subjects_short")), "Mathématiques"
    )
    driver.choose_filter(
        driver.ui.text("topic_filter", driver.ui.text("all_topics_short")), "Compter"
    )
    driver.visible(
        stars["objective"],
        absent=(synonyms["title"], driver.ui.text("game_done")),
    )
    driver.tap(stars["title"])
    driver.visible(stars["workedExample"])
    driver.press_back()
    driver.visible(stars["objective"], absent=(synonyms["title"], stars["workedExample"]))
    driver.tap(stars["title"])
    driver.visible(stars["workedExample"])
    driver.tap(driver.ui.text("play"))
    play_choices(stars, driver)
    driver.tap(driver.ui.text("replay"))
    driver.visible(driver.ui.text("question_progress", 1, 3))
    driver.tap(driver.ui.text("back_to_catalogue"))
    driver.visible(driver.ui.text("game_done"))
    driver.visible(driver.ui.text("best_score", 5, 6))
    driver.visible(stars["objective"])
    driver.tap(driver.ui.text("filters"), scroll_up_first=True)
    driver.visible(driver.ui.text("year_filter", "P1"))
    driver.visible(driver.ui.text("subject_filter", "Mathématiques"))
    driver.visible(driver.ui.text("topic_filter", "Compter"))
    # The year choices offer only years that keep a game, so P3 (no counting game) is not there.
    driver.tap(driver.ui.text("year_filter", "P1"))
    driver.visible(driver.ui.text("back_to_filters"), absent=("P3",))
    driver.tap(driver.ui.text("back_to_filters"))
    driver.tap(driver.ui.text("clear_filters"))
    show_only(synonyms, driver)
    driver.visible(synonyms["title"], absent=(stars["title"],))
    driver.tap(synonyms["title"])
    driver.visible(synonyms["workedExample"])
    driver.tap(driver.ui.text("play"))
    play_pairs(synonyms, driver)
    driver.tap(driver.ui.text("replay"))
    driver.visible(driver.ui.text("pair_progress", 0, 3))
    driver.tap(driver.ui.text("back_to_catalogue"))
    driver.visible(driver.ui.text("game_done"))
    driver.visible(driver.ui.text("best_score", 5, 6))
    driver.tap(driver.ui.text("filters"), scroll_up_first=True)
    driver.tap(driver.ui.text("clear_filters"))
    driver.tap(driver.ui.text("my_carnet"), scroll_up_first=True)
    driver.visible(driver.ui.text("carnet_title"))
    driver.visible(stars["title"])
    driver.visible(synonyms["title"])
    driver.visible(driver.ui.quantity("carnet_play_count", 1, 1))
    driver.tap(driver.ui.text("back_to_games"))
    driver.choose_filter(driver.ui.text("year_filter", driver.ui.text("all_years_short")), "P1")
    # « Rejouer » without an answer saved no place, so the game starts from its instructions (#285).
    driver.tap(stars["title"])
    driver.tap(driver.ui.text("play"))
    driver.visible(driver.ui.text("question_progress", 1, 3))
    first = shown_question(stars, driver)
    driver.tap(first["answer"])
    driver.visible(first["correctFeedback"], absent=(driver.switch_child,))
    driver.tap(driver.ui.text("back_to_catalogue"))
    # Back in a round that is still closing would only close it.
    driver.visible(driver.switch_child)
    driver.press_back()
    driver.visible(driver.ui.text("who_plays"))
    driver.tap("Bob")
    driver.visible(stars["title"], absent=(driver.ui.text("game_done"),))
    driver.tap(stars["title"])
    driver.tap(driver.ui.text("play"))
    driver.visible(driver.ui.text("question_progress", 1, 3), absent=(first["correctFeedback"],))
    answer_every_question(stars, driver)
    driver.tap(driver.ui.text("back_to_catalogue"))
    driver.visible(driver.ui.text("game_done"))
    driver.visible(driver.ui.text("best_score", 6, 6))
    driver.visible(driver.ui.text("playing_for", "Bob"), scroll_up_first=True)
    driver.tap(driver.switch_child, scroll_up_first=True)
    driver.tap("Alice")
    driver.tap(driver.ui.text("filters"))
    driver.tap(driver.ui.text("clear_filters"))
    show_only(synonyms, driver)
    driver.tap(synonyms["title"])
    driver.tap(driver.ui.text("play"))
    driver.visible(driver.ui.text("pair_progress", 0, 3))
    driver.restart_app()
    driver.visible(driver.ui.text("who_plays"))
    driver.visible("Alice")
    driver.visible("Bob")
    driver.tap("Alice")
    driver.choose_filter(driver.ui.text("year_filter", driver.ui.text("all_years_short")), "P1")
    driver.visible(driver.ui.text("game_done"), absent=("Réinitialiser les résultats",))
    driver.visible(driver.ui.text("best_score", 5, 6))
    driver.tap(driver.switch_child, scroll_up_first=True)
    driver.visible(
        "Alice",
        absent=(driver.ui.text("delete_child", "Alice"), driver.ui.text("delete_child", "Bob")),
    )
    driver.tap(driver.ui.text("parents_area"))
    driver.pass_parent_check()
    driver.tap(driver.ui.text("reset_child", driver.ui.text("of_name_elided", "Alice")))
    driver.tap(driver.ui.text("cancel"))
    driver.tap(driver.ui.text("back"), scroll_up_first=True)
    driver.tap("Alice")
    driver.visible(driver.ui.text("game_done"))
    driver.visible(driver.ui.text("best_score", 5, 6))
    driver.tap(driver.switch_child, scroll_up_first=True)
    driver.tap(driver.ui.text("parents_area"))
    driver.pass_parent_check()
    driver.tap(driver.ui.text("reset_child", driver.ui.text("of_name_elided", "Alice")))
    driver.tap(driver.ui.text("reset"))
    driver.tap(driver.ui.text("back"), scroll_up_first=True)
    driver.tap("Alice")
    driver.visible(stars["title"], absent=(driver.ui.text("game_done"),))
    driver.tap(stars["title"])
    driver.tap(driver.ui.text("play"))
    answer_every_question(stars, driver)
    driver.tap(driver.ui.text("back_to_catalogue"))
    driver.tap(driver.switch_child, scroll_up_first=True)
    driver.tap(driver.ui.text("parents_area"))
    answer = driver.parent_question()
    driver.enter_text(str(answer + 1))
    driver.tap(driver.ui.text("check"))
    driver.answer_is_cleared()
    driver.enter_text(str(answer))
    driver.tap(driver.ui.text("check"))
    driver.visible(driver.ui.text("parents_area"))
    driver.tap("Bob")
    driver.tap(driver.ui.text("delete_child", "Bob"))
    driver.visible("Supprimer Bob\u202f?")
    driver.tap(driver.ui.text("cancel"))
    driver.visible(driver.ui.text("delete_child", "Bob"))
    driver.tap(driver.ui.text("delete_child", "Bob"))
    driver.tap(driver.ui.text("delete"))
    driver.visible(
        driver.ui.text("delete_child", "Alice"), absent=(driver.ui.text("delete_child", "Bob"),)
    )
    driver.tap(driver.ui.text("back"), scroll_up_first=True)
    driver.visible("Alice", absent=("Bob",))
    driver.tap(driver.ui.text("add_child"))
    driver.pass_parent_check()
    driver.enter_text("Bob")
    driver.tap(driver.ui.text("add"))
    driver.tap("Bob")
    driver.visible(stars["title"], absent=(driver.ui.text("game_done"),))
    driver.tap(driver.ui.text("filters"))
    driver.tap(driver.ui.text("clear_filters"))
    show_only(synonyms, driver)
    driver.tap(synonyms["title"])
    driver.tap(driver.ui.text("play"))
    driver.visible(driver.ui.text("pair_progress", 0, 3))
    driver.press_back()
    driver.visible(synonyms["title"], absent=(driver.ui.text("pair_progress", 0, 3),))
    driver.press_back()
    driver.visible(driver.ui.text("who_plays"))
    driver.press_back()
    driver.app_left()
    driver.airplane_mode_is_on()


def play_two_starters(
    choices_id: str, pairs_id: str, empty_year: str, driver: InstalledApp = DRIVER
) -> None:
    """A tap-to-choose and a matching starter, offline, for two children whose results stay apart."""
    choices = bundled_game(choices_id, driver.app)
    pairs = bundled_game(pairs_id, driver.app)
    [chosen] = choices["classification"]
    [matched] = pairs["classification"]
    choices_best = driver.ui.text(
        "best_score", 2 * len(choices["questions"]) - 1, 2 * len(choices["questions"])
    )
    pairs_best = driver.ui.text("best_score", 2 * len(pairs["pairs"]) - 1, 2 * len(pairs["pairs"]))
    all_years = driver.ui.text("year_filter", driver.ui.text("all_years_short"))
    driver.airplane_mode_is_on()
    driver.restart_app()
    driver.visible(driver.ui.text("who_plays"))
    add_child("Alice", driver)
    add_child("Bob", driver)
    driver.tap("Alice")
    driver.visible(driver.ui.text("games"))
    driver.visible(choices["title"])
    driver.visible(pairs["title"])

    driver.choose_filter(all_years, choices["year"])
    driver.choose_filter(
        driver.ui.text("subject_filter", driver.ui.text("all_subjects_short")),
        classification_label(choices, chosen["subject"], app=driver.app),
    )
    driver.choose_filter(
        driver.ui.text("topic_filter", driver.ui.text("all_topics_short")),
        classification_label(choices, chosen["subject"], chosen["topics"][0], app=driver.app),
    )
    driver.visible(choices["objective"], absent=(pairs["title"],))
    driver.tap(choices["title"])
    driver.visible(choices["workedExample"])
    driver.press_back()
    driver.visible(choices["objective"], absent=(choices["workedExample"],))
    driver.tap(choices["title"])
    driver.visible(choices["workedExample"])
    driver.tap(driver.ui.text("play"))
    play_choices(choices, driver)
    driver.tap(driver.ui.text("back_to_catalogue"))
    driver.visible(driver.ui.text("game_done"))
    driver.visible(choices_best)

    driver.tap(driver.ui.text("filters"), scroll_up_first=True)
    # The year choices offer only years that keep a game, never the empty one.
    driver.tap(driver.ui.text("year_filter", choices["year"]))
    driver.visible(driver.ui.text("back_to_filters"), absent=(empty_year,))
    driver.tap(driver.ui.text("back_to_filters"))
    driver.tap(driver.ui.text("clear_filters"))
    driver.choose_filter(
        driver.ui.text("topic_filter", driver.ui.text("all_topics_short")),
        classification_label(pairs, matched["subject"], matched["topics"][0], app=driver.app),
    )
    driver.visible(pairs["objective"], absent=(choices["title"],))
    driver.tap(pairs["title"])
    driver.visible(pairs["workedExample"])
    driver.tap(driver.ui.text("play"))
    play_pairs(pairs, driver)
    driver.tap(driver.ui.text("back_to_catalogue"))
    driver.visible(pairs_best)

    driver.open_child_chooser()
    driver.tap("Bob")
    driver.tap(driver.ui.text("filters"))
    driver.tap(driver.ui.text("clear_filters"))
    driver.visible(choices["title"], absent=(driver.ui.text("game_done"),))
    driver.visible(driver.ui.text("playing_for", "Bob"), scroll_up_first=True)

    driver.restart_app()
    driver.visible(driver.ui.text("who_plays"))
    driver.visible("Bob")
    driver.tap("Alice")
    driver.visible(driver.ui.text("game_done"))
    driver.visible(pairs_best)
    driver.open_child_chooser()
    driver.tap(driver.ui.text("parents_area"))
    driver.pass_parent_check()
    driver.tap("Bob")
    driver.tap(driver.ui.text("delete_child", "Bob"))
    driver.visible(driver.ui.text("delete_child_title", "Bob"))
    driver.tap(driver.ui.text("delete"))
    driver.visible(
        driver.ui.text("delete_child", "Alice"), absent=(driver.ui.text("delete_child", "Bob"),)
    )
    driver.tap(driver.ui.text("back"), scroll_up_first=True)
    driver.visible("Alice", absent=("Bob",))
    driver.press_back()
    driver.app_left()
    driver.airplane_mode_is_on()


# Petits Pas keeps its own detailed walk, written before apps had their own folders.
DETAILED_WALKS: dict[str, Callable[[], None]] = {"petits-pas": play_starter}


def play_app_starters() -> None:
    """The app's walk through its bundled starters: its detailed walk, or the two-starter walk
    over the tap-to-choose and matching starters its flavor's smoke-test.json names."""
    walk = DETAILED_WALKS.get(APP.id)
    if walk is not None:
        walk()
        return
    plan_path = APP.folder / "smoke-test.json"
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        choices, pairs, empty_year = plan["choices"], plan["pairs"], plan["emptyYear"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise AssertionError(
            f"{plan_path}: name the app's choices and pairs starters and an emptyYear"
        ) from error
    play_two_starters(choices, pairs, empty_year=empty_year)


def run(report_directory: Path) -> int:
    report_directory.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    failure = None
    try:
        play_app_starters()
    except Exception:
        failure = traceback.format_exc()
        print(failure, file=sys.stderr)

    suite = ET.Element("testsuite", name="APK smoke", tests="1", failures=str(int(bool(failure))))
    case = ET.SubElement(
        suite,
        "testcase",
        name=f"{APP.name}: pupils play both starters in airplane mode",
        time=f"{time.monotonic() - started:.2f}",
    )
    if failure:
        ET.SubElement(
            case, "failure", message="The installed APK failed the UI smoke test"
        ).text = failure
    ET.ElementTree(suite).write(
        report_directory / "starters-smoke.xml", encoding="utf-8", xml_declaration=True
    )
    if failure:
        return 1
    print(f"{APP.name} offline APK smoke test passed.")
    return 0


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: smoke_test.py REPORT_DIRECTORY")
    return run(Path(sys.argv[1]))


if __name__ == "__main__":
    sys.exit(main())
