#!/usr/bin/env python3
"""Launch the installed Google Play version on a phone-sized emulator, as a family first sees it.

Install it in Google's local testing mode first:

    ./gradlew :app:installPlayCoverage -PappforkidsPlayApp=petits-pas
    python3 scripts/play_launch_test.py

The other emulator suites run the APK at the tablet's size with animations off. This one starts the
Play version cold several times at a phone's size with animations on, turns the phone, and fails
when the first screen is missing or Android logged a crash or a freeze. It clears the app's data.
"""

import sys

from smoke_test import DRIVER, UI

LAUNCHES = 3
SCALES = ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")


def problems() -> str:
    """Crashes and freezes of the app that Android has logged since the log was cleared."""
    events = DRIVER.adb("shell", "logcat", "-d", "-b", "events", "-s", "am_crash", "am_anr").stdout
    ours = [line for line in events.splitlines() if DRIVER.package in line]
    if not ours:
        return ""
    return "\n".join([*ours, DRIVER.adb("shell", "logcat", "-d", "-b", "crash").stdout])


def first_screen(step: str) -> None:
    try:
        DRIVER.visible(UI.text("who_plays"))
    except AssertionError as error:
        raise AssertionError(f"{step}: no first screen. {problems()}") from error
    if found := problems():
        raise AssertionError(f"{step}: {found}")
    print(f"{step}: the first screen is there", flush=True)


def main() -> int:
    DRIVER.adb("shell", "logcat", "-b", "all", "-c")
    DRIVER.adb("shell", "wm", "size", "1080x2340")
    DRIVER.adb("shell", "wm", "density", "420")
    for scale in SCALES:
        DRIVER.adb("shell", "settings", "put", "global", scale, "1")
    try:
        DRIVER.adb("shell", "pm", "clear", DRIVER.package)
        for number in range(1, LAUNCHES + 1):
            DRIVER.restart_app()
            first_screen(f"Launch {number}")
        DRIVER.adb("shell", "settings", "put", "system", "accelerometer_rotation", "0")
        for rotation in ("1", "0"):
            DRIVER.adb("shell", "settings", "put", "system", "user_rotation", rotation)
            first_screen(f"Turned to {rotation}")
    finally:
        for scale in SCALES:
            DRIVER.adb("shell", "settings", "put", "global", scale, "0")
        DRIVER.adb("shell", "wm", "size", "reset")
        DRIVER.adb("shell", "wm", "density", "reset")
    return 0


if __name__ == "__main__":
    sys.exit(main())
