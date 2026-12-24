#!/usr/bin/env python3
"""Installed release APK regressions; run on an isolated, rootable emulator.

This test replaces the app's private preferences with disposable fixtures. It must
never be run on a device containing family data. The app remains offline.
"""

import html
import json
import os
import tempfile

from app_registry import default_app_id, registry
from installed_app import InstalledApp

APP = registry().app(default_app_id())
DRIVER = InstalledApp(APP, os.environ.get("APPFORKIDS_PACKAGE", APP.application_id))
UI = DRIVER.ui
# LocalData.open stores all profiles, results, and saved places in the explicit "appforkids" file.
PREFS = f"/data/user/0/{DRIVER.package}/shared_prefs/appforkids.xml"


def seed(profiles: list[dict[str, str]], results: str) -> None:
    DRIVER.stop_app()
    xml = '<map><int name="schemaVersion" value="1" />'
    xml += '<string name="children">' + html.escape(json.dumps(profiles), quote=False)
    xml += (
        '</string><string name="results">' + html.escape(results, quote=False) + "</string></map>"
    )
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as fixture:
        fixture.write(xml)
        fixture.flush()
        DRIVER.adb("push", fixture.name, "/data/local/tmp/appforkids-regression.xml")
    owner = DRIVER.adb(
        "shell", "stat", "-c", "%u:%g", f"/data/user/0/{DRIVER.package}"
    ).stdout.strip()
    directory = f"/data/user/0/{DRIVER.package}/shared_prefs"
    DRIVER.adb("shell", "mkdir", "-p", directory)
    DRIVER.adb("shell", "chown", owner, directory)
    DRIVER.adb("shell", "chmod", "771", directory)
    DRIVER.adb("shell", "cp", "/data/local/tmp/appforkids-regression.xml", PREFS)
    DRIVER.adb("shell", "chown", owner, PREFS)
    DRIVER.adb("shell", "chmod", "660", PREFS)
    DRIVER.adb("shell", "restorecon", "-R", directory)
    DRIVER.adb("shell", "am", "start", "-W", "-n", DRIVER.activity)


def parent() -> None:
    DRIVER.pass_parent_check()


def main() -> None:
    DRIVER.airplane_mode_is_on()
    if DRIVER.adb("shell", "id", "-u").stdout.strip() != "0":
        raise SystemExit("Run adb root on an isolated emulator before this test")
    original = DRIVER.adb("shell", "wm", "user-rotation").stdout.split()
    DRIVER.adb("shell", "wm", "user-rotation", "lock", "0")
    profiles = [{"id": "a", "name": "I"}, {"id": "b", "name": "ı"}]
    seed(profiles, "{}")
    DRIVER.visible("I")
    DRIVER.visible(
        "ı",
        absent=(UI.text("profiles_unreadable"),),
    )
    DRIVER.tap("I")
    DRIVER.choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P1")
    DRIVER.choose_filter(UI.text("subject_filter", UI.text("all_subjects_short")), "Mathématiques")
    DRIVER.choose_filter(UI.text("topic_filter", UI.text("all_topics_short")), "Compter")
    DRIVER.tap(DRIVER.switch_child, scroll_up_first=True)
    try:
        DRIVER.adb("shell", "wm", "user-rotation", "lock", "1")
        DRIVER.visible(UI.text("who_plays"), rotation=1)
        DRIVER.tap("ı")
        DRIVER.tap(UI.text("filters"))
        DRIVER.visible(UI.text("year_filter", "P1"))
        DRIVER.visible(UI.text("subject_filter", "Mathématiques"))
        DRIVER.visible(UI.text("topic_filter", "Compter"))
    finally:
        DRIVER.adb("shell", "wm", "user-rotation", *original)

    profiles = [{"id": "a", "name": "Alice"}, {"id": "b", "name": "Bob"}]
    results = json.dumps(
        {
            "a": {
                "compter-les-etoiles": {"revision": 1, "count": 3},
                "les-mots-de-meme-sens": {"revision": 1, "count": 0},
            },
            "b": "damaged",
        }
    )
    seed(profiles, results)
    DRIVER.tap("Alice")
    DRIVER.tap(UI.text("repair_damaged_data"))
    parent()
    DRIVER.visible(UI.text("repair_keeps_readable"))
    DRIVER.tap(UI.text("cancel"))
    DRIVER.visible(UI.text("repair_damaged_data"))
    DRIVER.tap(UI.text("repair_damaged_data"))
    parent()
    DRIVER.tap(UI.text("repair"))
    DRIVER.visible(UI.text("game_done"), absent=(UI.text("repair_damaged_data"),))
    DRIVER.tap(DRIVER.switch_child, scroll_up_first=True)
    DRIVER.tap(UI.text("parents_area"))
    parent()
    DRIVER.tap("Bob")
    DRIVER.tap(UI.text("delete_child", "Bob"))
    DRIVER.tap(UI.text("delete"))
    DRIVER.tap(UI.text("back"))
    DRIVER.visible("Alice", absent=("Bob",))
    DRIVER.tap("Alice")
    DRIVER.visible(UI.text("game_done"))

    seed([{"id": "a", "name": "Alice"}], "{broken")
    DRIVER.tap(UI.text("repair_damaged_data"))
    parent()
    DRIVER.visible(UI.text("repair_loses_unreadable"))
    DRIVER.tap(UI.text("repair"))
    DRIVER.tap(UI.text("parents_area"))
    parent()
    DRIVER.tap(UI.text("reset_child", UI.text("of_name_elided", "Alice")))
    DRIVER.tap(UI.text("reset"))
    DRIVER.tap(UI.text("back"))
    DRIVER.tap("Alice")
    DRIVER.tap("Les étoiles à compter")
    DRIVER.tap(UI.text("play"))
    for answer in ("4", "6", "8"):
        DRIVER.tap(answer)
        DRIVER.tap(UI.text("finish") if answer == "8" else UI.text("next"))
    DRIVER.visible(UI.text("game_over"))
    DRIVER.airplane_mode_is_on()
    print("Installed APK recovery and session regressions passed.")


if __name__ == "__main__":
    main()
