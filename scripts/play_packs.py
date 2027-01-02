#!/usr/bin/env python3
"""Split an app's recordings for Google Play: the base app and one asset pack per game.

The base app keeps the shared sounds, every game's title and the built-in games that
app/src/<flavor>/play-packs.json names, one for each school year with games. Every other game gets
an on-demand pack, named after it, so a new game needs no change here. See docs/adr/0016.

  names   the packs, one per line; settings.gradle makes a Gradle project of each
  split   share a staged catalogue out over the base app and the packs
  check   a finished app bundle holds each approved clip once, in the right place, and no Java record

Only -PappforkidsPlayApp=<app> builds use this. Every APK still holds all the recordings.
"""

import argparse
import json
import shutil
import sys
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from struct import error as StructError
from struct import unpack_from
from zipfile import BadZipFile, ZipFile

from app_registry import AppProfile, registry
from audio_bundles import SHARED, BundleError, approved_clips, bundle_of, game_ids, sha256
from jsonio import DataError, encoded, read_json

CONFIG = "play-packs.json"
# Tells the app which games' recordings are in a pack. An APK has no such file.
INDEX = "audio/packs.json"
BASE = "base"

# https://support.google.com/googleplay/android-developer/answer/9859372
PACK_LIMIT = 100
PACK_WARNING = 90

# A Java record extends the first; D8 makes it extend the second, its stand-in for Android 13 and
# older. D8, run again on such a bundle, renames the stand-in to java.lang.Record, which Android has
# only from version 14. Google Play probably does this after upload: build 988 crashed at launch on
# an older Android looking for java.lang.Record, which the uploaded bundle did not contain.
RECORD_CLASSES = (b"Ljava/lang/Record;", b"Lcom/android/tools/r8/RecordTag;")
NO_SUPERCLASS = 0xFFFFFFFF


class PackError(Exception):
    pass


def pack_name(game_id: str) -> str:
    """Google Play allows letters, digits and underscores; game IDs have no underscore."""
    return "game_" + game_id.replace("-", "_")


def built_in_games(app: AppProfile) -> frozenset[str]:
    """The games whose recordings stay in the base app: one for each year with games."""
    path = app.folder / CONFIG
    if not path.is_file():
        raise PackError(f"{app.id} has no Google Play version: {path} is missing")
    config = read_json(path)
    chosen = config.get("builtInGames") if isinstance(config, dict) else None
    if (
        not isinstance(chosen, list)
        or not all(isinstance(game, str) for game in chosen)
        or set(config) != {"builtInGames"}
    ):
        raise PackError(f"{path}: expected builtInGames")
    games = app.assets / "games"
    years = {}
    for name in read_json(games / "catalogue.json")["games"]:
        game = read_json(games / name)
        years[game["id"]] = game["year"]
    unknown = [game for game in chosen if game not in years]
    if unknown:
        raise PackError(f"{path}: not in the catalogue: {', '.join(unknown)}")
    for year in sorted(set(years.values())):
        count = sum(years[game] == year for game in chosen)
        if count != 1:
            raise PackError(
                f"{path}: {year} has {count} built-in games. Name exactly one game of each year "
                "that has games, so a child can always play without a download."
            )
    return frozenset(chosen)


@dataclass(frozen=True)
class Plan:
    """Where each approved clip goes: BASE or a pack."""

    places: Mapping[str, str]
    packs: Mapping[str, str]  # game ID to pack name

    def clips_in(self, place: str) -> list[str]:
        return sorted(clip for clip, where in self.places.items() if where == place)


def plan(app: AppProfile) -> Plan:
    built_in = built_in_games(app)
    ids = game_ids(app)
    places, packs = {}, {}
    for clip in approved_clips(app):
        game = bundle_of(clip, ids)
        if game == SHARED or game in built_in or clip == f"game-{game}-title":
            places[clip] = BASE
        else:
            places[clip] = packs[game] = pack_name(game)
    if len(packs) > PACK_LIMIT:
        raise PackError(
            f"{app.id} needs {len(packs)} asset packs and Google Play allows {PACK_LIMIT}. "
            "Group 2 to 5 games of the same series in one pack (docs/adr/0016)."
        )
    return Plan(places, packs)


def warn_when_nearly_full(packs: int) -> None:
    if packs >= PACK_WARNING:
        print(
            f"::warning::{packs} of Google Play's {PACK_LIMIT} asset packs are in use. Group the "
            "games of a series before the limit is reached (docs/adr/0016).",
            file=sys.stderr,
        )


def pack_index(layout: Plan, sizes: Mapping[str, int]) -> dict[str, object]:
    """What the app reads: each downloaded game's pack and the size of its recordings."""
    games = {game: {"pack": name, "bytes": sizes[name]} for game, name in layout.packs.items()}
    return {"games": games}


def split(app: AppProfile, staged: Path, base: Path, packs: Path) -> None:
    """Copy a staged catalogue to `base`, and each pack's clips to `packs`/<pack>/src/main/assets."""
    layout = plan(app)
    present = {path.stem for path in (staged / "audio").glob("*.mp3")}
    if present != set(layout.places):
        difference = sorted(present ^ set(layout.places))
        raise PackError(f"{staged}: its clips are not the approved ones: {difference[:5]}")
    if base.exists():
        shutil.rmtree(base)
    shutil.copytree(staged, base, ignore=shutil.ignore_patterns("*.mp3"))
    sizes = dict.fromkeys(layout.packs.values(), 0)
    folders = {BASE: base / "audio"}
    for name in sizes:
        assets = packs / name / "src/main/assets"
        if assets.exists():
            shutil.rmtree(assets)
        folders[name] = assets / "audio"
        folders[name].mkdir(parents=True)
    for clip, place in layout.places.items():
        source = staged / "audio" / f"{clip}.mp3"
        shutil.copyfile(source, folders[place] / source.name)
        if place != BASE:
            sizes[place] += source.stat().st_size
    (base / INDEX).write_bytes(encoded(pack_index(layout, sizes)))


# The finished app bundle. Its manifests are protocol buffers (aapt2's Resources.proto):
# XmlNode.element = 1; XmlElement.name = 3, .attribute = 4, .child = 5; XmlAttribute.name = 2, .value = 3.


def _fields(data: bytes) -> Iterator[tuple[int, bytes]]:
    """The length-delimited fields of a protocol buffer message, skipping the numeric ones."""
    position = 0

    def varint() -> int:
        nonlocal position
        value = shift = 0
        while True:
            byte = data[position]
            position += 1
            value |= (byte & 0x7F) << shift
            shift += 7
            if byte < 0x80:
                return value

    while position < len(data):
        tag = varint()
        kind = tag & 7
        if kind == 0:
            varint()
        elif kind in (1, 5):
            position += 8 if kind == 1 else 4
        elif kind == 2:
            size = varint()
            yield tag >> 3, data[position : position + size]
            position += size
        else:
            raise PackError(f"unreadable manifest: field type {kind}")


def manifest_elements(node: bytes) -> Iterator[tuple[str, dict[str, str]]]:
    """Every element of a bundle's binary manifest with its attributes, outermost first."""
    for number, element in _fields(node):
        if number != 1:
            continue
        name, attributes, children = "", {}, []
        for field, value in _fields(element):
            if field == 3:
                name = value.decode()
            elif field == 4:
                attribute = dict(_fields(value))
                attributes[attribute[2].decode()] = attribute.get(3, b"").decode()
            elif field == 5:
                children.append(value)
        yield name, attributes
        for child in children:
            yield from manifest_elements(child)


def dex_superclasses(dex: bytes) -> set[bytes]:
    """What the classes in a .dex file extend. https://source.android.com/docs/core/runtime/dex-format"""
    strings, types = (unpack_from("<I", dex, offset)[0] for offset in (0x3C, 0x44))
    count, classes = unpack_from("<2I", dex, 0x60)
    found = {unpack_from("<I", dex, classes + 32 * index + 8)[0] for index in range(count)}
    names = set()
    for index in found - {NO_SUPERCLASS}:
        (string,) = unpack_from("<I", dex, types + 4 * index)
        (start,) = unpack_from("<I", dex, strings + 4 * string)
        while dex[start] & 0x80:  # The name follows its length, a ULEB128 number.
            start += 1
        names.add(dex[start + 1 : dex.index(0, start + 1)])
    return names


def check(app: AppProfile, bundle: Path, version_code: int | None = None) -> str:
    """Raise unless the bundle is this app's, with every approved clip once and in its place."""
    layout, approved = plan(app), approved_clips(app)
    found: dict[str, str] = {}
    with ZipFile(bundle) as archive:
        names = archive.namelist()
        modules = {name.split("/")[0] for name in names if "/manifest/" in name}
        expected = {BASE, *layout.packs.values()}
        if modules != expected:
            raise PackError(f"{bundle}: unexpected or missing packs: {sorted(modules ^ expected)}")
        for name in names:
            if name.endswith(".dex"):
                try:
                    superclasses = dex_superclasses(archive.read(name))
                except (StructError, IndexError, ValueError) as error:
                    raise PackError(f"{bundle}: {name} is not a readable .dex file") from error
                if superclasses & set(RECORD_CLASSES):
                    raise PackError(f"{bundle}: {name} has a Java record; write a final class")
            if not name.endswith(".mp3"):
                continue
            place, _, clip = name.removesuffix(".mp3").partition("/assets/audio/")
            if clip in found:
                raise PackError(f"{bundle}: {clip} is in both {found[clip]} and {place}")
            if layout.places.get(clip) != place:
                raise PackError(f"{bundle}: {name} belongs in {layout.places.get(clip)}")
            if sha256(archive.read(name)) != approved[clip]:
                raise PackError(f"{bundle}: {name} is not the approved recording")
            found[clip] = place
        missing = sorted(layout.places.keys() - found.keys())
        if missing:
            raise PackError(f"{bundle}: {len(missing)} clips are in no pack: {missing[:5]}")
        for module in sorted(modules):
            elements = list(
                manifest_elements(archive.read(f"{module}/manifest/AndroidManifest.xml"))
            )
            if module != BASE and "on-demand" not in (name for name, _ in elements):
                raise PackError(f"{bundle}: {module} is not downloaded on demand")
            if module == BASE:
                identity = elements[0][1]
        if version_code is not None and identity.get("versionCode") != str(version_code):
            raise PackError(f"{bundle}: versionCode {identity.get('versionCode')}")
        # The coverage build is what CI and the emulator use.
        if identity.get("package") not in (app.application_id, f"{app.application_id}.coverage"):
            raise PackError(f"{bundle}: it is the app {identity.get('package')}")
        sizes = dict.fromkeys(layout.packs.values(), 0)
        for info in archive.infolist():
            place = info.filename.split("/")[0]
            if place in sizes and info.filename.endswith(".mp3"):
                sizes[place] += info.file_size
        index = json.loads(archive.read(f"{BASE}/assets/{INDEX}"))
        if index != pack_index(layout, sizes):
            raise PackError(f"{bundle}: {INDEX} does not match the packs")
        size = sum(
            info.compress_size
            for info in archive.infolist()
            if info.filename.startswith(f"{BASE}/")
        )
    return (
        f"{len(found)} clips, each in one place: {len(layout.clips_in(BASE))} in the base app "
        f"({size / 1e6:.0f} MB in all) and the rest in {len(layout.packs)} packs"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("names", "split", "check"):
        command = commands.add_parser(name)
        command.add_argument("--app", required=True, help="registered app ID")
        if name == "split":
            for folder in ("staged", "base", "packs"):
                command.add_argument(folder, type=Path)
        elif name == "check":
            command.add_argument("bundle", type=Path)
            command.add_argument("--version-code", type=int)
    args = parser.parse_args()
    try:
        app = registry().app(args.app)
        if args.command == "names":
            names = sorted(plan(app).packs.values())
            warn_when_nearly_full(len(names))
            print("\n".join(names))
        elif args.command == "split":
            split(app, args.staged, args.base, args.packs)
        else:
            print(check(app, args.bundle, args.version_code))
            warn_when_nearly_full(len(plan(app).packs))
    except (OSError, ValueError, KeyError, DataError, BundleError, PackError, BadZipFile) as error:
        print(f"Google Play packs: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
