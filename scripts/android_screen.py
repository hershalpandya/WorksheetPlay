#!/usr/bin/env python3
"""Read and drive an Android screen over adb, knowing nothing about which app is on it.

Screens are read with ``uiautomator dump`` and kept until the next adb command, which may change
them; pass ``preserve_hierarchy=True`` for a command that does not. The installed-app scripts
find AppForKids controls on top of this in ``smoke_test.py``.
"""

import re
import subprocess
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

HIERARCHY = "/sdcard/appforkids-window.xml"
_hierarchy: ET.Element | None = None
_status_bar_rotation: str | None = None
_status_bar_frames: list[tuple[int, int, int, int]] = []


def adb(
    *arguments: str | Path, check: bool = True, preserve_hierarchy: bool = False
) -> subprocess.CompletedProcess[str]:
    global _hierarchy
    if not preserve_hierarchy:
        _hierarchy = None
    return subprocess.run(
        ["adb", *arguments], capture_output=True, text=True, check=check, timeout=30
    )


def read_hierarchy(*, fresh: bool = False) -> ET.Element | None:
    """Reuse a screen until input changes it or a lookup needs a fresh sample."""
    global _hierarchy
    if fresh or _hierarchy is None:
        # Delete the old file because uiautomator can exit zero without writing one.
        result = adb(
            "shell",
            f"rm -f {HIERARCHY} && uiautomator dump {HIERARCHY} >/dev/null && cat {HIERARCHY}",
            check=False,
            preserve_hierarchy=True,
        )
        _hierarchy = (
            ET.fromstring(result.stdout)
            if result.returncode == 0 and result.stdout.lstrip().startswith("<?xml")
            else None
        )
    return _hierarchy


def has_cached_screen() -> bool:
    """Whether ``read_hierarchy`` would return the last screen without reading a new one."""
    return _hierarchy is not None


def status_bar_frames(rotation: str) -> list[tuple[int, int, int, int]]:
    global _status_bar_rotation, _status_bar_frames
    if _status_bar_rotation != rotation:
        window = adb("shell", "dumpsys", "window", preserve_hierarchy=True).stdout
        _status_bar_frames = [
            (int(left), int(top), int(right), int(bottom))
            for left, top, right, bottom in re.findall(
                r"type=statusBars frame=\[(\d+),(\d+)\]\[(\d+),(\d+)\] visible=true", window
            )
        ]
        _status_bar_rotation = rotation
    return _status_bar_frames


def spaced(text: str | None) -> str:
    """French no-break spaces as plain ones: older Android reports them as typed, newer as spaces."""
    return (text or "").replace("\u00a0", " ").replace("\u202f", " ")


def display_size() -> tuple[int, int]:
    displays = adb("shell", "dumpsys", "window", "displays", preserve_hierarchy=True)
    size = re.search(r"cur=(\d+)x(\d+)", displays.stdout)
    if not size:
        raise AssertionError("Could not determine the current display size")
    return int(size[1]), int(size[2])


@contextmanager
def emulator_viewport(percent: int) -> Iterator[None]:
    """Temporarily shrink the disposable emulator's screen for the inset probes."""
    if adb("shell", "getprop", "ro.kernel.qemu").stdout.strip() != "1":
        raise AssertionError("Run viewport probes on a disposable emulator")
    global _status_bar_rotation
    sizes = re.findall(r"(\d+)x(\d+)", adb("shell", "wm", "size").stdout)
    width, height = map(int, sizes[-1])
    original = f"{width}x{height}" if len(sizes) > 1 else "reset"
    adb("shell", "wm", "size", f"{width * percent // 100}x{height * percent // 100}")
    _status_bar_rotation = None
    try:
        yield
    finally:
        adb("shell", "wm", "size", original)
        _status_bar_rotation = None


def wait_out_other_app_hang(hierarchy: ET.Element, package: str) -> bool:
    """Tap Wait on another app's "isn't responding" dialog; return whether there was one.

    A freshly booted API 36 emulator can hang System UI or the launcher for a moment, and the
    dialog then covers the app under test. A hang in ``package`` itself is left for the test
    to fail on.
    """
    wait = next(
        (n for n in hierarchy.iter("node") if n.get("resource-id") == "android:id/aerr_wait"),
        None,
    )
    if wait is None:
        return False
    focus = adb("shell", "dumpsys", "window", preserve_hierarchy=True).stdout
    hung = re.findall(r"mCurrentFocus=.*Application Not Responding: (\S+?)\}", focus)
    if not hung or package in hung:
        return False
    left, top, right, bottom = map(int, re.findall(r"\d+", wait.attrib["bounds"]))
    adb("shell", "input", "tap", str((left + right) // 2), str((top + bottom) // 2))
    print(f"Waited out a hang in {', '.join(hung)}")
    return True


def airplane_mode_is_on() -> None:
    result = adb("shell", "settings", "get", "global", "airplane_mode_on").stdout.strip()
    if result != "1":
        raise AssertionError(f"Expected airplane mode to be on, got {result!r}")
    wifi = adb("shell", "cmd", "wifi", "status").stdout
    if "Wifi is disabled" not in wifi:
        raise AssertionError(f"Expected Wi-Fi to be disabled, got {wifi!r}")
