#!/usr/bin/env python3
"""Play the reviewed worksheet fixtures through the installed preview APK."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from app_registry import default_app_id, registry
from app_strings import AppStrings
from game_format import completion_message
from installed_app import InstalledApp, parse_bounds, spaced, verify_apk_assets
from preview_review import prepare

APP = registry().app(default_app_id())
DRIVER = InstalledApp(APP, APP.preview_application_id)
RELEASE_PACKAGE = APP.application_id
UI = DRIVER.ui
# The preview is a debug build: its name comes from the debug strings.
PREVIEW = AppStrings.load(APP, "debug")
FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures"
P1_FIXTURE = FIXTURES / "les-jetons-a-reunir-preview.json"
P3_FIXTURE = FIXTURES / "les-mots-classifies-preview.json"
# Synthetic sorting games (#223): numbers below 5 or not for P1, words by syllables for P3.
SORTING_FIXTURES = (FIXTURES / "les-nombres-a-ranger.json", FIXTURES / "les-syllabes-a-ranger.json")


def open_fixture(fixture: Path) -> None:
    # The synthetic fixture reviews are recorded here; real worksheet reviews stay private.
    notes = {
        "answers": "Synthetic counting totals 5 and 7, the three documented synonym pairs,"
        " numbers sorted around 5, or words sorted by their spoken syllables.",
        "gradeFit": "P1 counting to 10, P3 synonym matching or P3 syllables, as described in"
        " the preview guides.",
        "regionalWording": "French wording uses the Belgian terms in the fixture.",
        "language": "Synthetic fixture text checked for French typography and reading level.",
    }
    with tempfile.TemporaryDirectory() as directory:
        evidence = Path(directory) / "review.json"
        prepare(fixture, evidence)
        review = json.loads(evidence.read_text(encoding="utf-8"))
        for lens, entry in review["reviews"].items():
            entry.update(reviewer="Synthetic fixture review", notes=notes[lens])
        evidence.write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")
        subprocess.run(
            ["bash", "scripts/preview-worksheet.sh", "--review", str(evidence), str(fixture)],
            check=True,
        )


def play_p1_worksheet() -> None:
    DRIVER.airplane_mode_is_on()
    open_fixture(P1_FIXTURE)
    DRIVER.visible(PREVIEW.text("app_name"))
    DRIVER.visible(UI.text("preview_draft"))
    DRIVER.visible("Les étoiles à compter")
    DRIVER.visible("Mathématiques → Compter")
    DRIVER.choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P1")
    DRIVER.visible("Les jetons à réunir")
    DRIVER.visible(UI.text("unclassified"))
    DRIVER.choose_filter(UI.text("subject_filter", UI.text("all_subjects_short")), "Mathématiques")
    DRIVER.visible("Les étoiles à compter", absent=("Les jetons à réunir",))
    DRIVER.tap(UI.text("filters"), scroll_up_first=True)
    DRIVER.tap(UI.text("clear_filters"))
    DRIVER.choose_filter(UI.text("topic_filter", UI.text("all_topics_short")), "Compter")
    DRIVER.visible("Les étoiles à compter", absent=("Les jetons à réunir", UI.text("unclassified")))
    DRIVER.choose_filter(UI.text("topic_filter", "Compter"), UI.text("all_topics"))
    DRIVER.choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P1")
    DRIVER.visible(UI.text("unclassified"))
    # The compact catalogue needs a shorter viewport to move the title under the taskbar.
    with DRIVER.emulator_viewport(80):
        for _ in range(5):
            DRIVER.visible("Les jetons à réunir")
            hierarchy = DRIVER.read_hierarchy()
            if hierarchy is None:
                raise AssertionError("Could not read the worksheet controls and taskbar")
            nodes = list(hierarchy.iter("node"))
            game = next(node for node in nodes if node.get("text") == "Les jetons à réunir")
            bar = next(
                node
                for node in nodes
                if node.get("resource-id") == "android:id/navigationBarBackground"
            )
            left, top, right, bottom = parse_bounds(game)
            nav_left, nav_top, nav_right, nav_bottom = parse_bounds(bar)
            x, y = (left + right) // 2, (top + bottom) // 2
            if nav_left <= x < nav_right and nav_top <= y < nav_bottom:
                break
            start = nav_top // 3
            end = min(start + nav_top - y + 20, nav_top * 3 // 4)
            DRIVER.adb("shell", "input", "swipe", str(x), str(start), str(x), str(end), "500")
        DRIVER.tap("Les jetons à réunir")
    DRIVER.visible("Exemple\u00a0: ● ● et ● font 3 jetons.")
    DRIVER.tap(UI.text("play"))
    DRIVER.visible("Combien de jetons en tout\u202f?")
    DRIVER.visible("● ● ●")
    DRIVER.visible("● ●")
    DRIVER.tap("4")
    DRIVER.visible("Compte chaque jeton des deux lignes.")
    DRIVER.tap("5")
    DRIVER.visible("Bravo, 3 et 2 font 5 jetons\u202f!")
    DRIVER.tap(UI.text("next"))
    DRIVER.visible("● ● ● ●")
    DRIVER.visible("● ● ●")
    DRIVER.tap("8")
    DRIVER.visible("Commence à 4 et compte encore 3 jetons.")
    DRIVER.tap("7")
    DRIVER.visible("Bravo, 4 et 3 font 7 jetons\u202f!")
    DRIVER.tap(UI.text("finish"))
    DRIVER.visible(UI.text("game_over"))
    DRIVER.visible(UI.text("completion_questions"))
    DRIVER.tap(UI.text("back_to_catalogue"))
    DRIVER.visible("Les jetons à réunir")
    DRIVER.airplane_mode_is_on()


def play_p3_worksheet() -> None:
    DRIVER.airplane_mode_is_on()
    open_fixture(P3_FIXTURE)
    DRIVER.visible(PREVIEW.text("app_name"))
    DRIVER.visible(UI.text("preview_draft"))
    DRIVER.choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P3")
    DRIVER.choose_filter(UI.text("topic_filter", UI.text("all_topics_short")), "Mots de même sens")
    if len(DRIVER.visible_matches("Les mots de même sens")) != 1:
        raise AssertionError("The matching draft must replace the bundled game in the preview")
    DRIVER.visible("Mathématiques → Compter\u202f; Français → Mots de même sens")
    DRIVER.choose_filter(UI.text("topic_filter", "Mots de même sens"), "Compter")
    if len(DRIVER.visible_matches("Les mots de même sens")) != 1:
        raise AssertionError("The draft must appear once under its counting topic")
    DRIVER.choose_filter(UI.text("topic_filter", "Compter"), "Mots de même sens")
    DRIVER.visible("Les mots de même sens", absent=("Les étoiles à compter",))
    DRIVER.tap("Les mots de même sens")
    DRIVER.tap(UI.text("play"))
    DRIVER.tap("content")
    # A chosen word shows « ● » before it as well as its colour.
    source_x = parse_bounds(DRIVER.visible("● content"))[0]
    answer_x = parse_bounds(DRIVER.visible("heureux"))[0]
    if source_x >= answer_x:
        raise AssertionError("The source words must be in the physical left column")
    DRIVER.tap("heureux")
    DRIVER.tap("commencer")
    DRIVER.tap("beau")
    hint = "Les acteurs entrent en scène. Quel mot peut remplacer «\u00a0commencer\u00a0»\u202f?"
    DRIVER.visible(hint)

    original_rotation = DRIVER.adb("shell", "wm", "user-rotation").stdout.split()
    try:
        DRIVER.adb("shell", "wm", "user-rotation", "lock", "0")
        DRIVER.visible(hint, rotation=0)
        DRIVER.adb("shell", "wm", "user-rotation", "lock", "1")
        DRIVER.visible(hint, rotation=1)
        DRIVER.visible(UI.text("pair_progress", 1, 3))
        if DRIVER.visible("● commencer").get("selected") != "true":
            raise AssertionError("Recreating the matching round must restore the selected tile")
        DRIVER.visible(UI.text("chosen_word", "commencer"))
    finally:
        DRIVER.adb("shell", "wm", "user-rotation", *original_rotation)

    DRIVER.tap("débuter")
    DRIVER.tap("joli")
    DRIVER.tap("beau")
    DRIVER.tap(UI.text("finish"))
    DRIVER.visible("Bravo, tu as retrouvé toutes les paires de synonymes\u202f!")
    DRIVER.airplane_mode_is_on()


def item_sets(game: dict[str, Any]) -> list[list[dict[str, Any]]]:
    """A sorting game's items followed by its item variations; a round sorts one set."""
    return [game["items"], *game.get("itemVariations", ())]


def play_sorting_worksheet(fixture: Path) -> None:
    """Sort every card of the set on screen, after one wrong basket, its hint and a rotation."""
    DRIVER.airplane_mode_is_on()
    open_fixture(fixture)
    game = json.loads(fixture.read_text(encoding="utf-8"))
    DRIVER.visible(UI.text("preview_draft"))
    DRIVER.choose_filter(UI.text("year_filter", UI.text("all_years_short")), game["year"])
    DRIVER.tap(game["title"])
    DRIVER.tap(UI.text("play"))
    items: list[dict[str, Any]] = DRIVER.only_one_on_screen(
        lambda labels: [
            items
            for items in item_sets(game)
            if all(spaced(item["text"]) in labels for item in items)
        ],
        f"set of items of {game['id']}",
    )
    count = len(items)
    DRIVER.visible(UI.text("sort_progress", 0, count))
    first = items[0]
    wrong = next(b["label"] for b in game["baskets"] if b["label"] != first["basket"])
    DRIVER.tap(first["text"])
    DRIVER.visible(UI.text("chosen_item", first["text"]))
    DRIVER.tap(wrong)
    DRIVER.visible(first["retryFeedback"])

    original_rotation = DRIVER.adb("shell", "wm", "user-rotation").stdout.split()
    try:
        DRIVER.adb("shell", "wm", "user-rotation", "lock", "0")
        DRIVER.visible(first["retryFeedback"], rotation=0)
        DRIVER.adb("shell", "wm", "user-rotation", "lock", "1")
        DRIVER.visible(first["retryFeedback"], rotation=1)
        if DRIVER.visible("● " + first["text"]).get("selected") != "true":
            raise AssertionError("Recreating the sorting round must restore the chosen card")
    finally:
        DRIVER.adb("shell", "wm", "user-rotation", *original_rotation)

    for sorted_count, item in enumerate(items, start=1):
        if sorted_count > 1:
            DRIVER.tap(item["text"])
        DRIVER.tap(item["basket"])
        DRIVER.visible(item["correctFeedback"])
        DRIVER.visible(UI.text("sort_progress", sorted_count, count))
    DRIVER.tap(UI.text("finish"))
    DRIVER.visible(UI.text("game_over"))
    DRIVER.visible(completion_message(game, UI))
    DRIVER.airplane_mode_is_on()


def verify_release_isolation(apk: str) -> None:
    # Inspect the exact signed artifact installed by the release smoke test.
    bundled_games = verify_apk_assets(Path(apk), APP)
    fixtures = {P1_FIXTURE.name, P3_FIXTURE.name, *(f.name for f in SORTING_FIXTURES)}
    leaked = sorted(fixtures.intersection(bundled_games))
    if leaked:
        raise AssertionError(f"Unexpected release fixtures leaked: {leaked}")
    with ZipFile(apk) as archive:
        for entry in archive.namelist():
            if (
                entry.startswith("classes")
                and entry.endswith(".dex")
                and b"worksheet-draft.json" in archive.read(entry)
            ):
                raise AssertionError("Release APK can still load the preview draft")

    result = DRIVER.adb("shell", "run-as", RELEASE_PACKAGE, "id", check=False)
    if result.returncode == 0 or "package not debuggable" not in result.stdout + result.stderr:
        raise AssertionError(
            "Expected the installed release APK to refuse draft injection: "
            + result.stdout
            + result.stderr
        )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: worksheet_smoke_test.py SIGNED_RELEASE_APK")
    play_p1_worksheet()
    play_p3_worksheet()
    for sorting_fixture in SORTING_FIXTURES:
        play_sorting_worksheet(sorting_fixture)
    print("P1 and P3 worksheet previews passed the offline APK smoke test.")
    verify_release_isolation(sys.argv[1])
    print("Signed release APK excludes the worksheet preview.")
