#!/usr/bin/env python3
"""Check the Google Play version's downloaded sounds on an emulator, with real packs and real taps.

Install it in Google's local testing mode first, which takes the packs from the device itself:

    ./gradlew :app:installPlayCoverage -PappforkidsPlayApp=petits-pas
    python3 scripts/play_sounds_suite.py [game ID ...]

With game IDs it only proves that those games, a new one for example, play from their packs.
Without, it runs the whole story: first download, replay, removal of the oldest game, the built-in
games, the parents' delete button, and whole games without their sound. The emulator has to be in
airplane mode, as scripts/test-devices.sh leaves it; local testing downloads all the same. The suite
adds a child of its own and leaves other profiles alone.
Local testing shows no network errors, no question about mobile data and no slow downloads.
"""

import argparse
import sys
import time
from collections.abc import Mapping
from typing import Any

from play_games import series_title
from play_packs import built_in_games, plan
from read_aloud_suite import APP, DRIVER, UI, clear_log, named, speaking, tap_speaker, wait_for
from smoke_test import add_child, answer_every_question, bundled_game

CHILD = "Zoe"
KEPT_GAMES = 10  # As PackAudio.KEPT_GAMES: the suite fails when they differ.
READY = UI.text("plays_offline")


def packs_on_device() -> set[str]:
    """The packs Google's library has unpacked in the app's own storage."""
    listing = DRIVER.adb("shell", "run-as", DRIVER.package, "ls", "files/assetpacks", check=False)
    return {name for name in listing.stdout.split() if name.startswith("game_")}


def open_catalogue() -> None:
    DRIVER.restart_app()
    DRIVER.tap(CHILD)


def tap_game(game: dict[str, Any]) -> None:
    series = series_title(APP, game["id"])
    if series:
        DRIVER.tap(series)
    DRIVER.tap(game["title"])


def plays_its_sound(game: dict[str, Any]) -> None:
    """The game is open, and its instructions sound: by themselves up to P2, on a tap from P3.

    The app names a clip once it has started.
    """
    DRIVER.visible(UI.text("play"))
    clip = f"game-{game['id']}-instructions"
    if clip not in named():
        wait_for(lambda: not speaking(), "the last clip to finish")
        if game["year"] in ("P1", "P2"):
            wait_for(lambda: clip in named(), f"{clip} to start by itself")
        else:
            wait_for(lambda: _speaker_starts(game, clip), f"{clip} to start", seconds=40)


def _speaker_starts(game: dict[str, Any], clip: str) -> bool:
    tap_speaker(game["instructions"])
    time.sleep(1)
    return clip in named()


def play_from_pack(game: dict[str, Any], packs: Mapping[str, str]) -> None:
    open_catalogue()
    clear_log()
    tap_game(game)
    plays_its_sound(game)
    if packs[game["id"]] not in packs_on_device():
        raise AssertionError(f"{game['id']} played, but its pack is not on the device")
    print(f"{game['id']}: downloaded and played", flush=True)


def ready_games_shown() -> int:
    """How many cards on the first screen of the list say they play without a connection."""
    hierarchy = DRIVER.read_hierarchy(fresh=True)
    if hierarchy is None:
        raise AssertionError("Could not read the screen")
    return sum(node.get("text") == READY for node in hierarchy.iter("node"))


def parents_area() -> None:
    DRIVER.restart_app()
    DRIVER.tap(UI.text("parents_area"))
    DRIVER.pass_parent_check()


def plays_without_sound(game: dict[str, Any], pack: str) -> None:
    """Offline, with a pack that can't come: the whole game still works, from start to score."""
    source = f"/sdcard/Android/data/{DRIVER.package}/files/local_testing/{pack}-master.apk"
    DRIVER.airplane_mode_is_on()
    DRIVER.adb("shell", "mv", source, f"{source}.away")
    try:
        open_catalogue()
        clear_log()
        tap_game(game)
        DRIVER.visible(UI.text("sound_missing"))
        wait_for(lambda: "sound-missing" in named(), "the app to say that the sound is not there")
        DRIVER.tap(UI.text("play_without_sound"))
        if game["year"] in ("P1", "P2"):
            DRIVER.pass_parent_check()
        DRIVER.tap(UI.text("play"))
        answer_every_question(game)
        DRIVER.visible(UI.text("replay"))
        spoken = [clip for clip in named() if clip.startswith(f"game-{game['id']}-")]
        if any(not clip.endswith("-title") for clip in spoken):
            raise AssertionError(f"{game['id']} has no pack but played {spoken}")
    finally:
        DRIVER.adb("shell", "mv", f"{source}.away", source)
    print(f"{game['id']}: played to the end without sound or connection", flush=True)


def whole_story(packs: Mapping[str, str]) -> None:
    parents_area()
    if packs_on_device():
        delete_sounds()
    DRIVER.visible(UI.text("sounds_none"))

    for game_id in sorted(built_in_games(APP)):
        open_catalogue()
        clear_log()
        game = bundled_game(game_id)
        tap_game(game)
        plays_its_sound(game)
    if packs_on_device():
        raise AssertionError(f"A built-in game downloaded something: {packs_on_device()}")
    print("The built-in games play without a download", flush=True)

    games = [bundled_game(game_id) for game_id in list(packs)[: KEPT_GAMES + 1]]
    for game in games[:KEPT_GAMES]:
        play_from_pack(game, packs)
    before = packs_on_device()
    # Playing the oldest again keeps it, so the second oldest goes when the eleventh game opens.
    play_from_pack(games[0], packs)
    if packs_on_device() != before:
        raise AssertionError("Playing a downloaded game again changed the packs")
    play_from_pack(games[KEPT_GAMES], packs)
    expected = {packs[game["id"]] for game in games} - {packs[games[1]["id"]]}
    wait_for(lambda: packs_on_device() == expected, "the least recently played game to go")
    print(f"{KEPT_GAMES} games stay, and the least recently played one went", flush=True)

    parents_area()
    delete_sounds()
    wait_for(lambda: not packs_on_device(), "every pack to go")
    DRIVER.restart_app()
    DRIVER.visible(CHILD)
    print("Deleting the sounds frees the space and keeps the profile", flush=True)

    for year in ("P1", "P3"):
        choices = (bundled_game(game_id) for game_id in packs)
        game = next(g for g in choices if g["year"] == year and g["type"] == "tap-to-choose")
        plays_without_sound(game, packs[game["id"]])


def delete_sounds() -> None:
    DRIVER.tap(UI.text("delete_sounds"))
    DRIVER.tap(UI.text("delete"))
    DRIVER.visible(UI.text("sounds_none"))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("games", nargs="*", help="only play these games from their packs")
    args = parser.parse_args()
    packs = plan(APP).packs
    if unknown := [game for game in args.games if game not in packs]:
        parser.error(f"not in a pack, so built in or not in the catalogue: {unknown}")
    DRIVER.restart_app()
    if CHILD not in DRIVER.screen_labels():
        add_child(CHILD)
    if args.games:
        for game_id in args.games:
            play_from_pack(bundled_game(game_id), packs)
    else:
        whole_story(packs)
    print("Downloaded sounds suite passed.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
