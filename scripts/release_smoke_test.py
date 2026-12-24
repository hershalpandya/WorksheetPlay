#!/usr/bin/env python3
"""Verify the signed update in place on a tablet with the starter installed."""

import json
import os
import re
import sys
from pathlib import Path
from zipfile import ZipFile

from app_registry import default_app_id, registry
from installed_app import InstalledApp, parse_bounds, verify_apk_assets
from jsonio import encoded, read_json, unique_fields

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests/fixtures"
APP = registry().app(default_app_id())
DRIVER = InstalledApp(APP, os.environ.get("APPFORKIDS_PACKAGE", APP.application_id))
UI = DRIVER.ui


def verify_catalogue(apk: Path) -> None:
    approved = {
        "compter-les-etoiles.json": FIXTURES / "compter-les-etoiles-corrige.json",
        "les-jetons-a-reunir.json": FIXTURES / "les-jetons-a-reunir.json",
        "les-mots-de-meme-sens.json": FIXTURES / "les-mots-de-meme-sens-corrige.json",
    }
    verify_apk_assets(apk, APP, expected_games=approved)
    with ZipFile(apk) as archive:
        # Ensure catalogue.json has no duplicate JSON keys.
        json.loads(archive.read("assets/games/catalogue.json"), object_pairs_hook=unique_fields)
        for name, fixture in approved.items():
            game = json.loads(archive.read(f"assets/games/{name}"), object_pairs_hook=unique_fields)
            if encoded(game) != encoded(read_json(fixture)):
                raise AssertionError(f"{name} differs from its approved fixture {fixture.name}")


def installed_version() -> tuple[int, str]:
    package = DRIVER.adb("shell", "dumpsys", "package", DRIVER.package).stdout
    version = re.search(r"versionCode=(\d+)", package)
    installed = re.search(r"firstInstallTime=(.+)", package)
    if not version or not installed:
        raise AssertionError("The family app is missing from the tablet")
    return int(version[1]), installed[1].strip()


def complete_starter_game() -> None:
    """Create progress through the signed starter's UI before updating it."""
    DRIVER.restart_app()
    DRIVER.tap(UI.text("add_child"))
    DRIVER.pass_parent_check()
    DRIVER.enter_text("Alice")
    DRIVER.tap(UI.text("add"))
    DRIVER.tap("Alice")
    DRIVER.tap("Les étoiles à compter")
    DRIVER.tap(UI.text("play"))
    for answer in ("4", "6", "8"):
        DRIVER.tap(answer)
        DRIVER.tap(UI.text("finish") if answer == "8" else UI.text("next"))
    DRIVER.tap(UI.text("back_to_catalogue"))
    DRIVER.visible(UI.text("game_done"))
    DRIVER.visible(UI.text("best_score", 6, 6))


def verify_installed_update(apk: Path) -> None:
    DRIVER.airplane_mode_is_on()
    baseline_version, first_install = installed_version()
    if baseline_version != 1:
        raise AssertionError(f"Expected the installed starter v1, got v{baseline_version}")
    complete_starter_game()
    installed = DRIVER.adb("install", "-r", apk)
    if "Success" not in installed.stdout:
        raise AssertionError(installed.stdout + installed.stderr)
    if installed_version() != (2, first_install):
        raise AssertionError("Expected an in-place update to version 2")
    DRIVER.restart_app()

    DRIVER.tap("Alice")
    DRIVER.choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P1")
    if len(DRIVER.visible_matches("Les étoiles à compter (corrigé)")) != 1:
        raise AssertionError("The corrected stars game must appear once in the P1 catalogue")
    DRIVER.visible(UI.text("previous_version_done"))
    DRIVER.tap("Les étoiles à compter (corrigé)")
    DRIVER.visible("Exemple corrigé : ★ ★ = 2")
    DRIVER.tap(UI.text("play"))
    DRIVER.tap("4")
    DRIVER.visible("Bravo, il y a 4 étoiles !")
    DRIVER.tap(UI.text("back_to_catalogue"))
    DRIVER.visible(UI.text("previous_version_done"))
    DRIVER.tap("Les étoiles à compter (corrigé)")
    DRIVER.visible(UI.text("question_progress", 1, 3))
    DRIVER.visible("Bravo, il y a 4 étoiles !")
    DRIVER.tap(UI.text("next"))
    DRIVER.visible(UI.text("question_progress", 2, 3))
    DRIVER.tap("6")
    DRIVER.tap(UI.text("next"))
    DRIVER.tap("8")
    DRIVER.tap(UI.text("finish"))
    DRIVER.tap(UI.text("back_to_catalogue"))
    DRIVER.visible(UI.text("game_done"), absent=(UI.text("previous_version_done"),))
    DRIVER.visible(UI.text("best_score", 6, 6))

    DRIVER.tap("Les jetons à réunir")
    DRIVER.tap(UI.text("play"))
    DRIVER.visible("Combien de jetons en tout ?")
    DRIVER.tap("5")
    DRIVER.visible("Bravo, 3 et 2 font 5 jetons !")
    DRIVER.tap(UI.text("back_to_catalogue"))
    DRIVER.visible("Les étoiles à compter (corrigé)")
    # Use a shorter viewport so the compact catalogue can scroll the filter under the bar.
    with DRIVER.emulator_viewport(50):
        for _ in range(5):
            target = DRIVER.visible(UI.text("filters"))
            left, top, right, bottom = parse_bounds(target)
            x, y = (left + right) // 2, (top + bottom) // 2
            hierarchy = DRIVER.read_hierarchy()
            if hierarchy is None or not (
                bars := DRIVER.status_bar_frames(hierarchy.attrib["rotation"])
            ):
                raise AssertionError("Could not determine the Android status-bar bounds")
            sl, st, sr, sb = bars[0]
            if sl <= x < sr and st <= y < sb:
                break
            _, height = DRIVER.display_size()
            start = 3 * height // 4
            # A swipe near the inset still has to travel past Android's touch slop.
            distance = max(48, y - sb + 32)
            end = max(height // 4, start - distance)
            DRIVER.adb("shell", "input", "swipe", str(x), str(start), str(x), str(end), "500")
        else:
            raise AssertionError(
                f"Could not position the filter button under the status bar: {target.attrib['bounds']}"
            )
        DRIVER.tap(UI.text("filters"))
    DRIVER.tap(UI.text("year_filter", "P1"))
    DRIVER.tap("P3")
    if len(DRIVER.visible_matches("Les mots de même sens")) != 1:
        raise AssertionError("The corrected synonyms game must appear once in the P3 catalogue")
    DRIVER.tap("Les mots de même sens")
    DRIVER.tap(UI.text("play"))
    DRIVER.tap("commencer")
    DRIVER.tap("beau")
    DRIVER.visible("Les acteurs entrent en scène. Quel mot peut remplacer « commencer » ?")
    DRIVER.tap("débuter")
    DRIVER.visible("Oui ! Le spectacle va commencer, il va débuter.")
    DRIVER.tap("content")
    DRIVER.tap("heureux")
    DRIVER.visible("Oui ! Sami est content : il est heureux.")
    DRIVER.airplane_mode_is_on()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: release_smoke_test.py SIGNED_UPDATE_APK")
    verify_catalogue(Path(sys.argv[1]))
    verify_installed_update(Path(sys.argv[1]))
    print("Signed P1 and P3 updates passed the offline in-place install check.")
