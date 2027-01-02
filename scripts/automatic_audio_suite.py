#!/usr/bin/env python3
"""Check automatic read-aloud with real taps and bundled audio in airplane mode."""

import sys

from read_aloud_suite import (
    DRIVER,
    UI,
    assert_silent_for,
    clear_log,
    named,
    speaking,
    tap_speaker,
    wait_for,
)

CHILD = "Camille"
COUNTING = "Les étoiles à compter"
SYNONYMS = "Les mots de même sens"
AUTOMATIC_AUDIO = "Lecture audio automatique"
SPEAKER_WAIT = "Attendre 15 secondes avant d’écouter (à partir de la P3)"
COUNTING_INSTRUCTIONS = "game-compter-les-etoiles-instructions"
# The starter's message for « content » paired with a wrong word.
SYNONYMS_HINT = "Sami est content de gagner. Quel mot dit aussi qu’il a de la joie\u202f?"
SYNONYMS_HINT_CLIP = "game-les-mots-de-meme-sens-retry-1"


def expect_clip(key: str) -> None:
    def plays_alone() -> bool:
        players = speaking()
        if players > 1:
            raise AssertionError(f"{players} clips played at once")
        return players == 1 and named() == [key]

    wait_for(plays_alone, f"only {key} playing", seconds=4)


def expect_silence() -> None:
    assert_silent_for(1)
    if named():
        raise AssertionError(f"Unexpected clips: {named()}")


def add_child(name: str = CHILD) -> None:
    DRIVER.tap(UI.text("add_child"))
    DRIVER.pass_parent_check()
    DRIVER.enter_text(name)
    DRIVER.tap(UI.text("add"))


def counting_game() -> None:
    DRIVER.tap(CHILD)
    clear_log()
    DRIVER.tap(COUNTING)
    expect_clip(COUNTING_INSTRUCTIONS)
    wait_for(lambda: speaking() == 0, "instructions to finish")
    assert_silent_for(1)
    if named() != [COUNTING_INSTRUCTIONS]:
        raise AssertionError(f"Instructions played more than once: {named()}")

    clear_log()
    DRIVER.tap(UI.text("play"))
    expect_silence()
    DRIVER.tap("3")
    expect_clip("game-compter-les-etoiles-retry-1")
    clear_log()
    DRIVER.tap("4")
    # A right answer is read too (#339), but the starter's right messages have no recording
    # yet (#304), so this one stays silent.
    DRIVER.visible("Bravo, il y a 4 étoiles !")
    expect_silence()
    clear_log()
    DRIVER.tap(UI.text("next"))
    expect_silence()
    DRIVER.tap(UI.text("back_to_catalogue"))


def matching_game() -> None:
    """A P3 game reads no instructions by itself (#191), only the message after a choice (#339)."""
    clear_log()
    DRIVER.tap(SYNONYMS)
    expect_silence()
    DRIVER.tap(UI.text("play"))
    expect_silence()
    DRIVER.tap("content")
    expect_silence()
    clear_log()
    DRIVER.tap("beau")
    # This starter names no recording for its hint, so it has no 🔊; ReadAloudAnswerTest covers that.
    expect_clip(SYNONYMS_HINT_CLIP)
    clear_log()
    DRIVER.tap("heureux")
    # No recording of a starter's right message yet (#304).
    DRIVER.visible("Oui ! Sami est content : il est heureux.")
    expect_silence()


def set_switch(label: str, enabled: bool) -> None:
    DRIVER.tap(UI.text("parents_area"))
    DRIVER.pass_parent_check()
    current = DRIVER.visible(label).get("checked")
    if current != str(not enabled).lower():
        raise AssertionError(f"Expected switch to be {not enabled}, found {current!r}")
    DRIVER.tap(label)
    if DRIVER.visible(label).get("checked") != str(enabled).lower():
        raise AssertionError(f"Expected switch to become {enabled}")
    DRIVER.tap(UI.text("back"), scroll_up_first=True)


def parent_switch() -> None:
    DRIVER.restart_app()
    set_switch(AUTOMATIC_AUDIO, False)
    add_child("Noah")
    DRIVER.restart_app()
    DRIVER.tap("Noah")
    clear_log()
    tap_speaker(COUNTING)
    expect_clip("game-compter-les-etoiles-title")
    clear_log()
    DRIVER.tap(COUNTING)
    expect_silence()
    tap_speaker(COUNTING)
    expect_clip("game-compter-les-etoiles-title")
    DRIVER.tap(UI.text("play"))
    clear_log()
    expect_silence()
    DRIVER.tap("3")
    expect_silence()
    DRIVER.tap("4")
    expect_silence()

    # A P3 message with a recording stays silent too.
    DRIVER.restart_app()
    DRIVER.tap("Noah")
    DRIVER.tap(SYNONYMS)
    DRIVER.tap(UI.text("play"))
    DRIVER.tap("content")
    clear_log()
    DRIVER.tap("beau")
    DRIVER.visible(SYNONYMS_HINT)
    expect_silence()

    DRIVER.restart_app()
    set_switch(AUTOMATIC_AUDIO, True)
    add_child("Lina")
    DRIVER.tap("Lina")
    clear_log()
    DRIVER.tap(COUNTING)
    expect_clip(COUNTING_INSTRUCTIONS)


def play_speaker_enabled() -> bool:
    """Whether the 🔊 of « Jouer » can be tapped; the text shows before this looks."""
    DRIVER.visible(UI.text("play"))
    label = UI.text("listen_to", UI.text("play"))
    hierarchy = DRIVER.read_hierarchy(fresh=True)
    nodes = hierarchy.iter("node") if hierarchy is not None else []
    states = [node.get("enabled") for node in nodes if node.get("content-desc") == label]
    if len(states) != 1:
        raise AssertionError(f"Expected one {label!r}, found {len(states)}")
    return states[0] == "true"


def speaker_wait_switch() -> None:
    """A P3 🔊 waits 15 seconds before it can be tapped, until a parent turns the wait off."""
    DRIVER.restart_app()
    DRIVER.tap("Lina")
    DRIVER.tap(SYNONYMS)
    if play_speaker_enabled():
        raise AssertionError("The 🔊 of a P3 game was enabled at once")
    wait_for(play_speaker_enabled, "the 🔊 to unlock", seconds=30)

    DRIVER.restart_app()
    set_switch(SPEAKER_WAIT, False)
    DRIVER.tap("Lina")
    DRIVER.tap(SYNONYMS)
    if not play_speaker_enabled():
        raise AssertionError("The 🔊 still waited after a parent turned the wait off")
    clear_log()
    expect_silence()
    DRIVER.restart_app()
    set_switch(SPEAKER_WAIT, True)


def main() -> int:
    DRIVER.airplane_mode_is_on()
    DRIVER.restart_app()
    add_child()
    counting_game()
    matching_game()
    parent_switch()
    speaker_wait_switch()
    print("Automatic audio suite passed.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
