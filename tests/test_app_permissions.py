"""Check that built apps ask for exactly the permissions we tell families about."""

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(1, str(Path(__file__).resolve().parent))

from app_permissions import (
    ALLOWED,
    PermissionsError,
    bundle_permissions,
    check,
    parse_badging,
)
from jsonio import read_json
from test_play_packs import node

APP = "be.example"
LIST = {"apk": ["{app}.OWN"], "aab": ["android.permission.WAKE_LOCK", "{app}.OWN"]}
RIGHT = {"android.permission.WAKE_LOCK", f"{APP}.OWN"}


class CheckTest(unittest.TestCase):
    def test_the_listed_permissions_pass(self) -> None:
        check("aab", APP, RIGHT, LIST)

    def test_an_added_permission_fails_and_is_named(self) -> None:
        with self.assertRaisesRegex(PermissionsError, "new permissions.*INTERNET"):
            check("aab", APP, RIGHT | {"android.permission.INTERNET"}, LIST)

    def test_a_vanished_permission_fails_and_is_named(self) -> None:
        with self.assertRaisesRegex(PermissionsError, "no longer asked for.*WAKE_LOCK"):
            check("aab", APP, {f"{APP}.OWN"}, LIST)

    def test_no_app_may_use_the_internet_itself(self) -> None:
        allowed = read_json(ALLOWED)
        for kind in ("apk", "aab"):
            self.assertNotIn("android.permission.INTERNET", allowed[kind])


class BadgingTest(unittest.TestCase):
    def test_reads_the_app_and_every_kind_of_request(self) -> None:
        output = (
            "package: name='be.example' versionCode='7' versionName='1.0'\n"
            "uses-permission: name='android.permission.WAKE_LOCK'\n"
            "uses-permission-sdk-23: name='android.permission.CAMERA'\n"
            "uses-feature: name='android.hardware.touchscreen'\n"
            "permission: be.example.OWN\n"
        )
        self.assertEqual(
            parse_badging(output),
            (APP, {"android.permission.WAKE_LOCK", "android.permission.CAMERA"}),
        )

    def test_output_without_an_app_fails(self) -> None:
        with self.assertRaisesRegex(PermissionsError, "did not name the app"):
            parse_badging("uses-permission: name='android.permission.WAKE_LOCK'\n")


class BundleTest(unittest.TestCase):
    def test_reads_the_permissions_of_every_module(self) -> None:
        def manifest(*requests: tuple[str, str]) -> bytes:
            children = [node(element, {"name": name}) for element, name in requests]
            return node("manifest", {"package": APP}, *children)

        with tempfile.TemporaryDirectory() as folder:
            bundle = Path(folder) / "app.aab"
            with zipfile.ZipFile(bundle, "w") as archive:
                archive.writestr(
                    "base/manifest/AndroidManifest.xml",
                    manifest(("uses-permission", "a.BASE")),
                )
                archive.writestr(
                    "game_x/manifest/AndroidManifest.xml",
                    manifest(("uses-permission-sdk-23", "a.PACK")),
                )
            self.assertEqual(bundle_permissions(bundle), (APP, {"a.BASE", "a.PACK"}))


if __name__ == "__main__":
    unittest.main()
