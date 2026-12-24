#!/usr/bin/env python3
"""Read, drive, and inspect an installed AppForKids build over adb.

Each ``InstalledApp`` instance keeps its own screen hierarchy cache, status-bar geometry, app
strings, and target package so multiple suites (release, preview, coverage) can drive different
packages without import-time globals or environment mutation.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import app_coverage
from app_registry import AppProfile
from app_strings import AppStrings
from game_format import AppVocabulary
from screen_reader import ReaderError, ScreenReader

REPO = Path(__file__).resolve().parents[1]
HIERARCHY = "/sdcard/appforkids-window.xml"
# Startup profile that AGP packages from the AndroidX libraries' baseline profiles (ADR 0002).
ART_PROFILE_ASSETS = ("assets/dexopt/baseline.prof", "assets/dexopt/baseline.profm")

AdbRunner = Callable[..., subprocess.CompletedProcess[str]]


def spaced(text: str | None) -> str:
    """French no-break spaces as plain ones: older Android reports them as typed, newer as spaces."""
    return (text or "").replace("\u00a0", " ").replace("\u202f", " ")


def parse_bounds(node: ET.Element) -> tuple[int, int, int, int]:
    """Parse an accessibility node's ``[l,t][r,b]`` bounds into ``(left, top, right, bottom)``."""
    left, top, right, bottom = map(int, re.findall(r"\d+", node.attrib["bounds"]))
    return left, top, right, bottom


def expected_apk_assets(app: AppProfile, bundled_games: Iterable[str]) -> set[str]:
    """Compute the exact set of APK ``assets/`` entries expected for ``app`` and its catalogue."""
    classifications = sorted(
        f"classification-v{version}.json" for version in AppVocabulary.for_app(app.id).digests
    )
    audio_manifest = app.assets / "audio/manifest.json"
    read_aloud_assets = (
        "assets/audio/manifest.json",
        *(f"assets/audio/{key}.mp3" for key in json.loads(audio_manifest.read_text())["clips"]),
    )
    art_manifest = REPO / "app/src/main/assets/art/manifest.json"
    look_art_assets = tuple(f"assets/art/{path}" for path in json.loads(art_manifest.read_text()))
    archive_index = app.assets / "game-archives/index.json"
    archive_assets: tuple[str, ...] = (
        (
            "assets/game-archives/index.json",
            *(
                f"assets/game-archives/{name}"
                for name in json.loads(archive_index.read_text())["games"]
            ),
        )
        if archive_index.is_file()
        else ()
    )
    series_assets = ("assets/series.json",) if (app.assets / "series.json").is_file() else ()
    return {
        *(f"assets/{name}" for name in classifications),
        *series_assets,
        "assets/games/catalogue.json",
        *(f"assets/games/{game}" for game in bundled_games),
        *ART_PROFILE_ASSETS,
        *read_aloud_assets,
        *look_art_assets,
        *archive_assets,
    }


def verify_apk_assets(
    apk: Path, app: AppProfile, expected_games: Iterable[str] | None = None
) -> list[str]:
    """Verify an APK's ``assets/`` inventory matches ``app`` and return its bundled game filenames."""
    with ZipFile(apk) as archive:
        catalogue = "assets/games/catalogue.json"
        bundled_games: list[str] = json.loads(archive.read(catalogue))["games"]
        if expected_games is not None:
            want = sorted(expected_games)
            if not isinstance(bundled_games, list) or sorted(bundled_games) != want:
                raise AssertionError(
                    f"Expected one entry per approved game {want}, got {bundled_games}"
                )
        expected = expected_apk_assets(app, bundled_games)
        actual = {entry for entry in archive.namelist() if entry.startswith("assets/")}
        extra = sorted(actual - expected)
        missing = sorted(expected - actual)
        if extra or missing:
            raise AssertionError(f"Unexpected APK assets (extra={extra}, missing={missing})")
    return bundled_games


def _default_adb_runner(
    arguments: tuple[str | Path, ...], *, check: bool = True
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["adb", *arguments], capture_output=True, text=True, check=check, timeout=30
    )


class InstalledApp:
    """Drives one installed AppForKids package on an attached Android device or emulator."""

    def __init__(
        self,
        app: AppProfile,
        package: str | None = None,
        *,
        adb_runner: AdbRunner | None = None,
    ) -> None:
        self.app = app
        self.ui = AppStrings.load(app)
        self.package = package or app.application_id
        self.activity = f"{self.package}/be.hershalpandya.appforkids.MainActivity"
        self.switch_child = self.ui.text("change_child")
        self.parent_question_pattern = self.ui.pattern(
            "parent_question", r"(\d+)", r"([+×])", r"(\d+)"
        )
        self._adb_runner = adb_runner or _default_adb_runner
        self._hierarchy: ET.Element | None = None
        self._reader: ScreenReader | None = None
        # When the last tap on a text was sent: what it shows cannot have appeared before.
        self.tapped_at: float | None = None
        self._status_bar_rotation: str | None = None
        self._status_bar_frames: list[tuple[int, int, int, int]] = []

    def adb(
        self, *arguments: str | Path, check: bool = True, preserve_hierarchy: bool = False
    ) -> subprocess.CompletedProcess[str]:
        if not preserve_hierarchy:
            self._hierarchy = None
        return self._adb_runner(arguments, check=check)

    @contextmanager
    def persistent_reader(self) -> Iterator[None]:
        """Read screens through one running helper (emulators only), else one dump each time.

        Meanwhile no other UiAutomation can connect, ``uiautomator dump`` included.
        """
        try:
            self._reader = ScreenReader.start()
        except ReaderError as error:
            print(f"Reading screens with uiautomator dump: {error}", flush=True)
        try:
            yield
        finally:
            self._close_reader()

    def _close_reader(self) -> None:
        if self._reader is not None:
            self._reader.close()
            self._reader = None

    def read_hierarchy(self, *, fresh: bool = False) -> ET.Element | None:
        """Reuse a screen until input changes it or a lookup needs a fresh sample."""
        if fresh or self._hierarchy is None:
            text = self._read_screen()
            self._hierarchy = (
                ET.fromstring(text) if text and text.lstrip().startswith("<?xml") else None
            )
        return self._hierarchy

    def _read_screen(self) -> str | None:
        """The screen's XML from the running helper, else from ``uiautomator dump``."""
        if self._reader is not None:
            try:
                return self._reader.read()
            except ReaderError as error:
                print(f"Reading screens with uiautomator dump from now on: {error}", flush=True)
                self._close_reader()
        # Delete the old file because uiautomator can exit zero without writing one.
        result = self.adb(
            "shell",
            f"rm -f {HIERARCHY} && uiautomator dump {HIERARCHY} >/dev/null && cat {HIERARCHY}",
            check=False,
            preserve_hierarchy=True,
        )
        return result.stdout if result.returncode == 0 else None

    def has_cached_screen(self) -> bool:
        """Whether ``read_hierarchy`` would return the last screen without reading a new one."""
        return self._hierarchy is not None

    def status_bar_frames(self, rotation: str) -> list[tuple[int, int, int, int]]:
        if self._status_bar_rotation != rotation:
            window = self.adb("shell", "dumpsys", "window", preserve_hierarchy=True).stdout
            self._status_bar_frames = [
                (int(left), int(top), int(right), int(bottom))
                for left, top, right, bottom in re.findall(
                    r"type=statusBars frame=\[(\d+),(\d+)\]\[(\d+),(\d+)\] visible=true", window
                )
            ]
            self._status_bar_rotation = rotation
        return self._status_bar_frames

    def display_size(self) -> tuple[int, int]:
        displays = self.adb("shell", "dumpsys", "window", "displays", preserve_hierarchy=True)
        size = re.search(r"cur=(\d+)x(\d+)", displays.stdout)
        if not size:
            raise AssertionError("Could not determine the current display size")
        return int(size[1]), int(size[2])

    @contextmanager
    def emulator_viewport(self, percent: int) -> Iterator[None]:
        """Temporarily shrink the disposable emulator's screen for the inset probes."""
        if self.adb("shell", "getprop", "ro.kernel.qemu").stdout.strip() != "1":
            raise AssertionError("Run viewport probes on a disposable emulator")
        sizes = re.findall(r"(\d+)x(\d+)", self.adb("shell", "wm", "size").stdout)
        width, height = map(int, sizes[-1])
        original = f"{width}x{height}" if len(sizes) > 1 else "reset"
        self.adb("shell", "wm", "size", f"{width * percent // 100}x{height * percent // 100}")
        self._status_bar_rotation = None
        try:
            yield
        finally:
            self.adb("shell", "wm", "size", original)
            self._status_bar_rotation = None

    def wait_out_other_app_hang(self, hierarchy: ET.Element) -> bool:
        """Tap Wait on another app's ANR dialog; leave hangs in ``self.package`` to fail."""
        wait = next(
            (n for n in hierarchy.iter("node") if n.get("resource-id") == "android:id/aerr_wait"),
            None,
        )
        if wait is None:
            return False
        focus = self.adb("shell", "dumpsys", "window", preserve_hierarchy=True).stdout
        hung = re.findall(r"mCurrentFocus=.*Application Not Responding: (\S+?)\}", focus)
        if not hung or self.package in hung:
            return False
        left, top, right, bottom = parse_bounds(wait)
        self.adb("shell", "input", "tap", str((left + right) // 2), str((top + bottom) // 2))
        print(f"Waited out a hang in {', '.join(hung)}")
        return True

    def airplane_mode_is_on(self) -> None:
        result = self.adb("shell", "settings", "get", "global", "airplane_mode_on").stdout.strip()
        if result != "1":
            raise AssertionError(f"Expected airplane mode to be on, got {result!r}")
        wifi = self.adb("shell", "cmd", "wifi", "status").stdout
        if "Wifi is disabled" not in wifi:
            raise AssertionError(f"Expected Wi-Fi to be disabled, got {wifi!r}")

    def stop_app(self) -> None:
        app_coverage.save(self.package)
        self.adb("shell", "am", "force-stop", self.package)

    def restart_app(self) -> None:
        self.stop_app()
        launched = self.adb("shell", "am", "start", "-W", "-n", self.activity)
        if "Status: ok" not in launched.stdout:
            raise AssertionError(launched.stdout + launched.stderr)

    def press_back(self) -> None:
        """The system Back key, which Android 16 delivers only to a back callback (#205)."""
        self.adb("shell", "input", "keyevent", "KEYCODE_BACK")
        time.sleep(1)

    def app_left(self) -> None:
        """Back from the first screen leaves the app instead of staying on it."""
        focus: list[str] = []
        for _ in range(10):
            window = self.adb("shell", "dumpsys", "window").stdout
            focus = [line.strip() for line in window.splitlines() if "mCurrentFocus" in line]
            if focus and not any(f"{self.package}/" in line for line in focus):
                return
            time.sleep(0.5)
        raise AssertionError(f"Back from the first screen did not leave the app: {focus}")

    def visible_matches(
        self,
        text: str,
        *,
        absent: tuple[str, ...] = (),
        rotation: int | None = None,
        scroll_up_first: bool = False,
        for_tap: bool = False,
    ) -> list[ET.Element]:
        deadline = time.monotonic() + 20
        last_labels = []
        attempts = 0
        reuse = self.has_cached_screen()
        while time.monotonic() < deadline:
            hierarchy = self.read_hierarchy(fresh=not reuse)
            nodes = (
                [node for node in hierarchy.iter("node") if node.get("package") == self.package]
                if hierarchy is not None
                else []
            )
            if hierarchy is not None:
                matches = [
                    node
                    for node in nodes
                    if spaced(node.get("text")) == spaced(text) and node.get("enabled") == "true"
                ]
                if not matches:
                    matches = [
                        node
                        for node in nodes
                        if spaced(node.get("text")).casefold() == spaced(text).casefold()
                        and node.get("enabled") == "true"
                    ]
                    if len({node.get("text") for node in matches}) > 1:
                        raise AssertionError(f"Ambiguous capitalization for {text!r}")
                if not matches:
                    # A control that shows its current value after its label, such as the filters
                    # button once a filter is chosen: « Filtres : P1 » (#238).
                    matches = [
                        node
                        for node in nodes
                        if re.match(re.escape(spaced(text)) + r" ?: ", spaced(node.get("text")))
                        and node.get("enabled") == "true"
                    ]
                if matches and (rotation is None or hierarchy.get("rotation") == str(rotation)):
                    parents = {child: parent for parent in hierarchy.iter() for child in parent}
                    targets = []
                    for match in matches:
                        target = match
                        while target.get("clickable") != "true" and target in parents:
                            parent = parents[target]
                            if parent.get("class") == "android.widget.ListView":
                                match.set("test-selectable", "true")
                                target = match
                                break
                            target = parent
                        targets.append(target if target.get("clickable") == "true" else match)
                    if for_tap:
                        left, top, right, bottom = parse_bounds(targets[0])
                        x, y = (left + right) // 2, (top + bottom) // 2
                        navigation = [
                            node
                            for node in hierarchy.iter("node")
                            if node.get("resource-id") == "android:id/navigationBarBackground"
                        ]
                        bottom_obscured = any(
                            nl <= x < nr and nt <= y < nb
                            for nl, nt, nr, nb in (parse_bounds(bar) for bar in navigation)
                        )
                        top_obscured = any(
                            sl <= x < sr and st <= y < sb
                            for sl, st, sr, sb in self.status_bar_frames(
                                hierarchy.attrib["rotation"]
                            )
                        )
                        if top_obscured or bottom_obscured:
                            ancestor = targets[0]
                            while ancestor.get("scrollable") != "true" and ancestor in parents:
                                ancestor = parents[ancestor]
                            if ancestor.get("scrollable") != "true":
                                raise AssertionError(
                                    f"Touch control {text!r} is obscured by a system bar"
                                )
                            left, top, right, bottom = parse_bounds(ancestor)
                            height = bottom - top
                            start, end = (
                                (top + height // 4, top + 3 * height // 4)
                                if top_obscured
                                else (top + 3 * height // 4, top + height // 4)
                            )
                            self.adb(
                                "shell",
                                "input",
                                "swipe",
                                str((left + right) // 2),
                                str(start),
                                str((left + right) // 2),
                                str(end),
                                "300",
                            )
                            reuse = False
                            continue
                    labels = {node.get("text", "") for node in nodes}
                    if unexpected := labels.intersection(absent):
                        raise AssertionError(f"Unexpected visible labels: {sorted(unexpected)!r}")
                    return targets
                last_labels = [node.get("text") for node in nodes if node.get("text")]
                if self.wait_out_other_app_hang(hierarchy):
                    reuse = False
                    time.sleep(1)
                    continue
            if reuse:
                reuse = False
                continue
            scrollable = next((node for node in nodes if node.get("scrollable") == "true"), None)
            if scrollable is not None:
                left, top, right, bottom = parse_bounds(scrollable)
                height = bottom - top
                scroll_down = (attempts % 8 < 4) != scroll_up_first
                start, end = (
                    (top + 3 * height // 4, top + height // 4)
                    if scroll_down
                    else (top + height // 4, top + 3 * height // 4)
                )
                self.adb(
                    "shell",
                    "input",
                    "swipe",
                    str((left + right) // 2),
                    str(start),
                    str((left + right) // 2),
                    str(end),
                    "300",
                )
            attempts += 1
            time.sleep(0.2)
        raise AssertionError(f"Expected visible text {text!r}. Last app labels: {last_labels!r}")

    def visible(
        self,
        text: str,
        *,
        absent: tuple[str, ...] = (),
        rotation: int | None = None,
        scroll_up_first: bool = False,
        for_tap: bool = False,
    ) -> ET.Element:
        return self.visible_matches(
            text,
            absent=absent,
            rotation=rotation,
            scroll_up_first=scroll_up_first,
            for_tap=for_tap,
        )[0]

    def described(self, description: str) -> None:
        """Wait for a view whose accessible description is `description`, like the points card."""
        deadline = time.monotonic() + 20
        seen: set[str] = set()
        while time.monotonic() < deadline:
            hierarchy = self.read_hierarchy(fresh=True)
            if hierarchy is not None:
                seen = {
                    node.get("content-desc", "")
                    for node in hierarchy.iter("node")
                    if node.get("package") == self.package
                }
                if spaced(description) in {spaced(text) for text in seen}:
                    return
            time.sleep(0.2)
        raise AssertionError(f"Expected description {description!r}. Last descriptions: {seen!r}")

    def tap(self, text: str, *, scroll_up_first: bool = False) -> None:
        node = self.visible(text, scroll_up_first=scroll_up_first, for_tap=True)
        if node.get("clickable") != "true" and node.get("test-selectable") != "true":
            raise AssertionError(f"Expected a touch control for {text!r}")
        left, top, right, bottom = parse_bounds(node)
        self.tapped_at = time.monotonic()
        self.adb("shell", "input", "tap", str((left + right) // 2), str((top + bottom) // 2))

    def choose_filter(self, label: str, choice: str) -> None:
        self.tap(self.ui.text("filters"), scroll_up_first=True)
        self.tap(label)
        self.tap(choice)

    def find_text_field(self, *, fresh: bool = False) -> ET.Element | None:
        """Read the open dialog's single enabled text field, if available."""
        hierarchy = self.read_hierarchy(fresh=fresh)
        if hierarchy is None:
            return None
        editors = [
            node
            for node in hierarchy.iter("node")
            if node.get("package") == self.package
            and node.get("class") == "android.widget.EditText"
            and node.get("enabled") == "true"
        ]
        if len(editors) > 1:
            raise AssertionError("Expected a single visible text field")
        return editors[0] if editors else None

    def text_field(self) -> ET.Element:
        deadline = time.monotonic() + 20
        editor = self.find_text_field()
        while editor is None and time.monotonic() < deadline:
            editor = self.find_text_field(fresh=True)
            if editor is None:
                time.sleep(0.2)
        if editor is not None:
            return editor
        raise AssertionError("Expected a visible text field")

    def dialog_opens_ready_to_type(self) -> None:
        """The dialog's field is focused with the keyboard up, without tapping it."""
        deadline = time.monotonic() + 10
        focused = keyboard = False
        fresh = False
        while time.monotonic() < deadline:
            editor = self.find_text_field(fresh=fresh)
            focused = editor is not None and editor.get("focused") == "true"
            keyboard = (
                "mInputShown=true"
                in self.adb("shell", "dumpsys", "input_method", preserve_hierarchy=True).stdout
            )
            if focused and keyboard:
                return
            fresh = True
            time.sleep(0.3)
        raise AssertionError(
            "Expected a focused field and a visible keyboard "
            f"(focused={focused}, keyboard={keyboard})"
        )

    def dialog_in_top_half(self) -> None:
        """Keep the field clear of a docked or low floating keyboard."""
        _, height = self.display_size()
        bottom = parse_bounds(self.text_field())[3]
        if bottom > height // 2:
            raise AssertionError(f"Text field ends at {bottom}px, below half of {height}px")

    def answer_is_cleared(self) -> None:
        """A wrong parent-check answer must not have to be deleted before retrying."""
        self.visible(self.ui.text("try_again"))
        if self.text_field().get("text"):
            raise AssertionError("A wrong answer must leave the parent-check field empty")

    def parent_question(self) -> int:
        """Wait for the parent check and return the answer to the question it asks."""
        deadline = time.monotonic() + 20
        fresh = False
        while time.monotonic() < deadline:
            hierarchy = self.read_hierarchy(fresh=fresh)
            if hierarchy is not None:
                for node in hierarchy.iter("node"):
                    asked = self.parent_question_pattern.fullmatch(node.get("text") or "")
                    if node.get("package") == self.package and asked:
                        left, operator, right = int(asked[1]), asked[2], int(asked[3])
                        answer = left * right if operator == "×" else left + right
                        if answer < 10:
                            raise AssertionError(f"Parent check answer {answer} has one digit")
                        return answer
            fresh = True
            time.sleep(0.2)
        raise AssertionError("Expected the parent check question")

    def pass_parent_check(self) -> None:
        self.enter_text(str(self.parent_question()))
        self.tap(self.ui.text("check"))

    def enter_text(self, value: str) -> None:
        """Focus the visible editor and verify input before submitting its dialog."""
        deadline = time.monotonic() + 20
        tapped = fresh = False
        while time.monotonic() < deadline:
            editor = self.find_text_field(fresh=fresh)
            if editor is not None:
                if editor.get("focused") == "true" and tapped:
                    self.adb("shell", "input", "text", value)
                    self.visible(value)
                    return
                left, top, right, bottom = parse_bounds(editor)
                self.adb(
                    "shell", "input", "tap", str((left + right) // 2), str((top + bottom) // 2)
                )
                tapped = True
            fresh = True
            time.sleep(0.2)
        raise AssertionError("Text field did not become focused")

    def screen_labels(self) -> set[str]:
        """Every text on screen through spaced(), or none while the screen cannot be read."""
        hierarchy = self.read_hierarchy(fresh=True)
        if hierarchy is None:
            return set()
        return {spaced(node.get("text")) for node in hierarchy.iter("node")}

    def only_one_on_screen(self, matching: Callable[[set[str]], list[Any]], what: str) -> Any:
        """Wait until exactly one candidate matches the screen's labels, and return it."""
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            shown = matching(self.screen_labels())
            if len(shown) == 1:
                return shown[0]
            time.sleep(0.2)
        raise AssertionError(f"Expected exactly one {what} on screen")

    def open_child_chooser(self) -> None:
        """Scroll the header fully into view and tap it until the chooser opens."""
        width, height = self.display_size()
        for _ in range(3):
            self.adb(
                "shell",
                "input",
                "swipe",
                str(width // 2),
                str(height // 3),
                str(width // 2),
                str(height * 5 // 6),
                "300",
            )
            time.sleep(0.5)
            self.tap(self.switch_child, scroll_up_first=True)
            time.sleep(1)
            hierarchy = self.read_hierarchy(fresh=True)
            if hierarchy is not None and any(
                spaced(node.get("text")) == spaced(self.ui.text("who_plays"))
                for node in hierarchy.iter("node")
            ):
                return
        raise AssertionError("The child chooser did not open")
