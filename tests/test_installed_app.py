"""Tests for InstalledApp through its interface with an injected fake adb runner."""

import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from collections.abc import Callable
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from app_registry import registry  # noqa: E402
from installed_app import (  # noqa: E402
    InstalledApp,
    expected_apk_assets,
    parse_bounds,
    spaced,
    verify_apk_assets,
)
from screen_reader import ReaderError, ScreenReader  # noqa: E402

DIALOG = ET.fromstring(
    '<hierarchy rotation="0"><node text="System UI isn\'t responding" package="android" />'
    '<node text="Wait" resource-id="android:id/aerr_wait" package="android"'
    ' clickable="true" bounds="[736,820][1824,916]" /></hierarchy>'
)
APP_XML = '<?xml version="1.0"?><hierarchy rotation="0"><node text="Petits Pas" package="app" /></hierarchy>'


class FakeReader(ScreenReader):
    """A running helper that answers from a list instead of a device."""

    def __init__(self, answers: list[str | None | ReaderError]) -> None:
        self.answers = answers
        self.closed = False

    def read(self) -> str | None:
        answer = self.answers.pop(0)
        if isinstance(answer, ReaderError):
            raise answer
        return answer

    def close(self) -> None:
        self.closed = True


def focus_on(package: str) -> str:
    return f"  mCurrentFocus=Window{{b96e3e8 u0 Application Not Responding: {package}}}\n"


def make_driver(
    handler: Callable[[tuple[str | Path, ...]], str] | None = None,
    package: str = "app",
) -> tuple[InstalledApp, list[tuple[str | Path, ...]]]:
    calls: list[tuple[str | Path, ...]] = []
    app = registry().app("petits-pas")

    def runner(
        arguments: tuple[str | Path, ...], *, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        calls.append(arguments)
        stdout = handler(arguments) if handler is not None else ""
        return subprocess.CompletedProcess(arguments, 0, stdout, "")

    return InstalledApp(app, package, adb_runner=runner), calls


class InstalledAppTest(unittest.TestCase):
    def test_another_apps_hang_is_waited_out(self) -> None:
        driver, calls = make_driver(lambda args: focus_on("com.android.systemui"))
        self.assertTrue(driver.wait_out_other_app_hang(DIALOG))
        self.assertIn(("shell", "input", "tap", "1280", "868"), calls)

    def test_a_hang_in_the_app_under_test_is_left_to_fail(self) -> None:
        driver, calls = make_driver(lambda args: focus_on("app"))
        self.assertFalse(driver.wait_out_other_app_hang(DIALOG))
        self.assertNotIn("tap", [call[2] for call in calls if len(call) > 2])

    def test_a_screen_without_the_dialog_is_left_alone(self) -> None:
        driver, calls = make_driver()
        self.assertFalse(driver.wait_out_other_app_hang(ET.fromstring(APP_XML)))
        self.assertEqual(calls, [])

    def test_hierarchy_cache_reuses_and_invalidates_on_input(self) -> None:
        driver, calls = make_driver(lambda args: APP_XML)
        self.assertFalse(driver.has_cached_screen())
        first = driver.read_hierarchy()
        self.assertIsNotNone(first)
        self.assertTrue(driver.has_cached_screen())
        driver.read_hierarchy()
        self.assertEqual(len(calls), 1)
        driver.adb("shell", "dumpsys", "window", preserve_hierarchy=True)
        self.assertTrue(driver.has_cached_screen())
        driver.adb("shell", "input", "tap", "1", "2")
        self.assertFalse(driver.has_cached_screen())

    def test_a_tap_on_a_text_is_timed(self) -> None:
        xml = (
            '<?xml version="1.0"?><hierarchy rotation="0"><node text="Jouer" package="app"'
            ' enabled="true" clickable="true" bounds="[0,100][100,150]" /></hierarchy>'
        )
        driver, _ = make_driver(lambda args: xml if "uiautomator" in str(args) else "")
        self.assertIsNone(driver.tapped_at)
        before = time.monotonic()
        driver.tap("Jouer")
        self.assertGreaterEqual(driver.tapped_at or 0.0, before)

    def test_screens_come_from_the_running_reader(self) -> None:
        driver, calls = make_driver()
        reader = FakeReader([APP_XML, None])
        with (
            mock.patch.object(ScreenReader, "start", return_value=reader),
            driver.persistent_reader(),
        ):
            self.assertIsNotNone(driver.read_hierarchy(fresh=True))
            self.assertIsNone(driver.read_hierarchy(fresh=True))
        self.assertEqual([], calls)
        self.assertTrue(reader.closed)

    def test_a_reader_that_stops_gives_way_to_uiautomator_dump(self) -> None:
        driver, calls = make_driver(lambda args: APP_XML)
        reader = FakeReader([ReaderError("gone")])
        with (
            mock.patch.object(ScreenReader, "start", return_value=reader),
            driver.persistent_reader(),
            redirect_stdout(io.StringIO()) as said,
        ):
            self.assertIsNotNone(driver.read_hierarchy(fresh=True))
            self.assertTrue(reader.closed)
            driver.read_hierarchy(fresh=True)
        self.assertEqual(2, len(calls))
        self.assertIn("gone", said.getvalue())

    def test_a_reader_that_cannot_start_leaves_uiautomator_dump(self) -> None:
        driver, calls = make_driver(lambda args: APP_XML)
        with (
            mock.patch.object(ScreenReader, "start", side_effect=ReaderError("no d8")),
            redirect_stdout(io.StringIO()),
            driver.persistent_reader(),
        ):
            self.assertIsNotNone(driver.read_hierarchy(fresh=True))
        self.assertEqual(1, len(calls))

    def test_spaced_and_parse_bounds(self) -> None:
        self.assertEqual(spaced("a\u00a0b\u202fc"), "a b c")
        node = ET.fromstring('<node bounds="[10,20][110,220]" />')
        self.assertEqual(parse_bounds(node), (10, 20, 110, 220))

    def test_visible_matches_exact_casefold_and_filter_suffix(self) -> None:
        xml = (
            '<?xml version="1.0"?><hierarchy rotation="0">'
            '<node text="Filtres : P1" package="app" enabled="true" clickable="true"'
            ' bounds="[0,0][100,50]" />'
            '<node text="Bonjour" package="app" enabled="true" clickable="true"'
            ' bounds="[0,60][100,110]" />'
            "</hierarchy>"
        )
        driver, _ = make_driver(lambda args: xml)
        self.assertEqual(len(driver.visible_matches("Filtres")), 1)
        self.assertEqual(len(driver.visible_matches("bonjour")), 1)
        with self.assertRaises(AssertionError):
            driver.visible_matches("Filtres", absent=("Bonjour",))

    def test_parent_question_and_pass_parent_check(self) -> None:
        app = registry().app("petits-pas")
        asked = InstalledApp(app, "app").ui.text("parent_question", 3, "×", 7)
        xml = (
            '<?xml version="1.0"?><hierarchy rotation="0">'
            f'<node text="{asked}" package="app" enabled="true" bounds="[0,0][100,50]" />'
            '<node class="android.widget.EditText" package="app" enabled="true"'
            ' focused="true" bounds="[0,60][100,110]" />'
            '<node text="21" package="app" enabled="true" clickable="true"'
            ' bounds="[0,60][100,110]" />'
            f'<node text="{InstalledApp(app, "app").ui.text("check")}" package="app"'
            ' enabled="true" clickable="true" bounds="[0,120][100,170]" />'
            "</hierarchy>"
        )
        driver, calls = make_driver(lambda args: xml)
        self.assertEqual(driver.parent_question(), 21)
        driver.pass_parent_check()
        self.assertIn(("shell", "input", "text", "21"), calls)

    def test_expected_apk_assets_pins_approved_classification_versions(self) -> None:
        app = registry().app("petits-pas")
        expected = expected_apk_assets(app, ["compter-les-etoiles.json"])
        self.assertIn("assets/classification-v1.json", expected)
        self.assertIn("assets/classification-v8.json", expected)
        self.assertNotIn("assets/classification-v99.json", expected)
        self.assertIn("assets/games/compter-les-etoiles.json", expected)
        self.assertIn("assets/dexopt/baseline.prof", expected)
        with tempfile.TemporaryDirectory() as folder:
            apk = Path(folder) / "test.apk"
            with ZipFile(apk, "w") as archive:
                archive.writestr(
                    "assets/games/catalogue.json",
                    json.dumps({"games": ["compter-les-etoiles.json"]}),
                )
                for asset in expected:
                    if asset != "assets/games/catalogue.json":
                        archive.writestr(asset, b"x")
            self.assertEqual(
                verify_apk_assets(apk, app, expected_games=["compter-les-etoiles.json"]),
                ["compter-les-etoiles.json"],
            )
            with ZipFile(apk, "a") as archive:
                archive.writestr("assets/classification-v99.json", b"{}")
            with self.assertRaises(AssertionError):
                verify_apk_assets(apk, app)
            apk_extra = Path(folder) / "extra.apk"
            with ZipFile(apk_extra, "w") as archive:
                archive.writestr(
                    "assets/games/catalogue.json",
                    json.dumps({"games": ["compter-les-etoiles.json"]}),
                )
                for asset in expected:
                    if asset != "assets/games/catalogue.json":
                        archive.writestr(asset, b"x")
                archive.writestr("assets/unexpected.txt", b"oops")
            with self.assertRaises(AssertionError):
                verify_apk_assets(apk_extra, app)


if __name__ == "__main__":
    unittest.main()
