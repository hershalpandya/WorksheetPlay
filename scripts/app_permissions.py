#!/usr/bin/env python3
"""Check that built apps ask for exactly the Android permissions in config/permissions.json.

A library can add a permission without any change to our own code. Families are told what the app
can do, so a change here also changes the privacy text: see docs/child-selection-privacy.md.
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from app_registry import REPO
from jsonio import DataError, read_json
from play_packs import PackError, manifest_elements

ALLOWED = REPO / "config/permissions.json"


class PermissionsError(Exception):
    """An app asks for other permissions than the ones we tell families about."""


def bundle_permissions(bundle: Path) -> tuple[str, set[str]]:
    """The application ID of an app bundle and every permission any of its modules asks for."""
    package, asked = "", set()
    with ZipFile(bundle) as archive:
        for name in archive.namelist():
            if not name.endswith("/manifest/AndroidManifest.xml"):
                continue
            for element, attributes in manifest_elements(archive.read(name)):
                if element == "manifest":
                    package = attributes["package"]
                elif element.startswith("uses-permission"):
                    asked.add(attributes["name"])
    return package, asked


def parse_badging(output: str) -> tuple[str, set[str]]:
    """The same from `aapt dump badging`."""
    package = re.search(r"^package: name='([^']+)'", output, re.M)
    if not package:
        raise PermissionsError("aapt did not name the app")
    return package[1], set(re.findall(r"^uses-permission[\w-]*: name='([^']+)'", output, re.M))


def apk_permissions(apk: Path) -> tuple[str, set[str]]:
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if not sdk:
        raise PermissionsError("Set ANDROID_HOME to the Android SDK")
    aapt = Path(sdk) / "build-tools/36.0.0" / ("aapt.exe" if sys.platform == "win32" else "aapt")
    return parse_badging(
        subprocess.run(
            [aapt, "dump", "badging", apk], check=True, capture_output=True, text=True
        ).stdout
    )


def check(kind: str, package: str, asked: set[str], allowed: dict[str, list[str]]) -> None:
    """Raise when an app's permissions differ from the list for an APK (apk) or a bundle (aab)."""
    expected = {name.replace("{app}", package) for name in allowed[kind]}
    added, gone = sorted(asked - expected), sorted(expected - asked)
    if added or gone:
        raise PermissionsError(
            f"{package} ({kind}): new permissions {added}, no longer asked for {gone}. "
            "If this is meant, update config/permissions.json and the privacy text "
            "(docs/child-selection-privacy.md)."
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path, help="built .apk and .aab files")
    args = parser.parse_args()
    try:
        allowed = read_json(ALLOWED)
        for file in args.files:
            kind = file.suffix.removeprefix(".")
            if kind not in allowed:
                raise PermissionsError(f"{file}: not an .apk or .aab file")
            read = bundle_permissions if kind == "aab" else apk_permissions
            package, asked = read(file)
            check(kind, package, asked, allowed)
            print(f"{package} ({kind}): the {len(asked)} expected permissions")
    except (
        OSError,
        KeyError,
        DataError,
        PackError,
        PermissionsError,
        BadZipFile,
        subprocess.CalledProcessError,
    ) as error:
        print(f"Permissions: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
