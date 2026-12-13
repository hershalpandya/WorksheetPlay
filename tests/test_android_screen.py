"""Another app's hang on a fresh emulator is waited out; a hang in the app under test is not."""

import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import android_screen  # noqa: E402

# The dialog a fresh API 36 emulator showed in CI, cut down to the Wait button.
DIALOG = ET.fromstring(
    '<hierarchy rotation="0"><node text="System UI isn\'t responding" package="android" />'
    '<node text="Wait" resource-id="android:id/aerr_wait" package="android"'
    ' clickable="true" bounds="[736,820][1824,916]" /></hierarchy>'
)
APP = ET.fromstring('<hierarchy rotation="0"><node text="Petits Pas" package="app" /></hierarchy>')


def focus_on(package: str) -> str:
    return f"  mCurrentFocus=Window{{b96e3e8 u0 Application Not Responding: {package}}}\n"


class WaitOutOtherAppHangTest(unittest.TestCase):
    def run_with(self, hierarchy: ET.Element, window: str) -> tuple[bool, list[tuple[str, ...]]]:
        calls: list[tuple[str, ...]] = []

        def adb(*arguments: str, **_: object) -> subprocess.CompletedProcess[str]:
            calls.append(arguments)
            return subprocess.CompletedProcess(arguments, 0, window, "")

        with mock.patch.object(android_screen, "adb", adb), mock.patch("builtins.print"):
            return android_screen.wait_out_other_app_hang(hierarchy, "app"), calls

    def test_another_apps_hang_is_waited_out(self) -> None:
        waited, calls = self.run_with(DIALOG, focus_on("com.android.systemui"))
        self.assertTrue(waited)
        self.assertIn(("shell", "input", "tap", "1280", "868"), calls)

    def test_a_hang_in_the_app_under_test_is_left_to_fail(self) -> None:
        waited, calls = self.run_with(DIALOG, focus_on("app"))
        self.assertFalse(waited)
        self.assertNotIn("tap", [call[2] for call in calls if len(call) > 2])

    def test_a_screen_without_the_dialog_is_left_alone(self) -> None:
        waited, calls = self.run_with(APP, "")
        self.assertFalse(waited)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
