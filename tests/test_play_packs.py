"""Check the Google Play split: where each clip goes, the staged folders and the app bundle."""

import io
import json
import re
import struct
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(1, str(Path(__file__).resolve().parent))

import play_packs
from app_registry import registry
from audio_bundles import approved_clips, bundle_of, game_ids
from play_packs import PackError, built_in_games, check, manifest_elements, plan, split
from test_audio_bundles import TempApp, write_manifest

# Game ID to school year. « ancien » exists only in the archive.
GAMES = {"compter": "p1", "compter-plus": "p1", "lire": "p2", "ecrire": "p2"}
BUILT_IN = ["compter", "lire"]
CLIPS = {
    "play": b"shared play",
    "game-over": b"shared game over",
    "game-compter-title": b"compter title",
    "game-compter-retry-1": b"compter retry",
    "game-compter-plus-title": b"compter plus title",
    "game-compter-plus-retry-1": b"compter plus retry",
    "game-compter-plus-retry-2": b"compter plus second retry",
    "game-lire-title": b"lire title",
    "game-lire-retry-1": b"lire retry",
    "game-ecrire-title": b"ecrire title",
    "game-ecrire-retry-1": b"ecrire retry",
    "game-ancien-title": b"ancien title",
    "game-ancien-retry-1": b"ancien retry",
}
PACKS = {
    "ancien": "game_ancien",
    "compter-plus": "game_compter_plus",
    "ecrire": "game_ecrire",
}
IN_PACKS = {
    "game-ancien-retry-1": "game_ancien",
    "game-compter-plus-retry-1": "game_compter_plus",
    "game-compter-plus-retry-2": "game_compter_plus",
    "game-ecrire-retry-1": "game_ecrire",
}
PLACES = {key: IN_PACKS.get(key, "base") for key in CLIPS}
PACKAGE = "be.example"


def add_games(app: TempApp, games: dict[str, str]) -> None:
    folder = app.assets / "games"
    catalogue = folder / "catalogue.json"
    names = json.loads(catalogue.read_text())["games"]
    for game, year in games.items():
        (folder / f"{game}.json").write_text(json.dumps({"id": game, "year": year}))
        names.append(f"{game}.json")
    catalogue.write_text(json.dumps({"games": names}))


def configure(app: TempApp, built_in: list[str]) -> None:
    (app.folder / "play-packs.json").write_text(json.dumps({"builtInGames": built_in}))


def checkout(
    root: Path,
    games: dict[str, str] = GAMES,
    clips: dict[str, bytes] = CLIPS,
    built_in: list[str] = BUILT_IN,
) -> TempApp:
    app = TempApp("petits-pas", "Petits Pas", PACKAGE, "fr-BE", "fwb", ("p1",), (), root=root)
    (app.assets / "games").mkdir(parents=True)
    (app.assets / "games/catalogue.json").write_text('{"games": []}')
    add_games(app, games)
    (app.assets / "game-archives").mkdir()
    (app.assets / "game-archives/ancien@1.json").write_text('{"id": "ancien"}')
    (app.assets / "audio").mkdir()
    write_manifest(app, clips)
    configure(app, built_in)
    return app


def files(folder: Path) -> dict[str, bytes]:
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


# aapt2's binary XML: just enough protocol buffers to write a manifest.


def varint(value: int) -> bytes:
    out = bytearray()
    while value > 0x7F:
        out.append(value & 0x7F | 0x80)
        value >>= 7
    return bytes([*out, value])


def field(number: int, data: bytes) -> bytes:
    return varint(number << 3 | 2) + varint(len(data)) + data


def node(name: str, attributes: dict[str, str] | None = None, *children: bytes) -> bytes:
    element = field(3, name.encode())
    for key, value in (attributes or {}).items():
        # The resource ID (field 5) is a number, which the reader must skip.
        element += field(4, field(2, key.encode()) + field(3, value.encode()) + b"\x28\x07")
    for child in children:
        element += field(5, child)
    return field(1, element)


RECORD_TAG = "Lcom/android/tools/r8/RecordTag;"


def dex(name: str, superclass: str) -> bytes:
    """The parts of a .dex file that say what its one class extends."""
    strings = [bytes([len(text)]) + text.encode() + b"\0" for text in (name, superclass)]
    ids, types, classes = 0x70, 0x78, 0x80
    data = classes + 32
    header = bytearray(0x70)
    struct.pack_into("<2I", header, 0x38, 2, ids)
    struct.pack_into("<2I", header, 0x40, 2, types)
    struct.pack_into("<2I", header, 0x60, 1, classes)
    return b"".join(
        [
            header,
            struct.pack("<2I", data, data + len(strings[0])),
            struct.pack("<2I", 0, 1),
            struct.pack("<8I", 0, 1, 1, 0, 0, 0, 0, 0),
            *strings,
        ]
    )


def bundle_members() -> dict[str, bytes]:
    """The members of a right app bundle for the temporary checkout."""
    base = node("manifest", {"package": PACKAGE, "versionCode": "7"}, node("application"))
    on_demand = node(
        "manifest",
        {"package": PACKAGE},
        node("module", None, node("delivery", None, node("on-demand"))),
    )
    index = {
        game: {"pack": name, "bytes": sum(len(CLIPS[key]) for key in CLIPS if PLACES[key] == name)}
        for game, name in PACKS.items()
    }
    members = {
        "base/manifest/AndroidManifest.xml": base,
        "base/assets/audio/packs.json": json.dumps({"games": index}).encode(),
    }
    for name in PACKS.values():
        members[f"{name}/manifest/AndroidManifest.xml"] = on_demand
    for key, data in CLIPS.items():
        members[f"{PLACES[key]}/assets/audio/{key}.mp3"] = data
    return members


class PackTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.temporary = Path(temporary.name)
        self.app = checkout(self.temporary / "app")


class PlanTest(PackTestCase):
    def test_base_holds_shared_titles_and_built_in_games(self) -> None:
        layout = plan(self.app)
        self.assertEqual(dict(layout.places), PLACES)
        self.assertEqual(dict(layout.packs), PACKS)
        self.assertEqual(layout.clips_in("game_ancien"), ["game-ancien-retry-1"])
        self.assertEqual(built_in_games(self.app), frozenset(BUILT_IN))

    def test_a_new_game_gets_its_own_pack(self) -> None:
        add_games(self.app, {"nouveau-jeu": "p1"})
        write_manifest(self.app, {**CLIPS, "game-nouveau-jeu-retry-1": b"new"})
        layout = plan(self.app)
        self.assertEqual(layout.packs["nouveau-jeu"], "game_nouveau_jeu")
        self.assertEqual(layout.places["game-nouveau-jeu-retry-1"], "game_nouveau_jeu")

    def test_a_game_without_clips_or_with_only_its_title_gets_no_pack(self) -> None:
        add_games(self.app, {"sans-clip": "p1", "titre-seul": "p1"})
        write_manifest(self.app, {**CLIPS, "game-titre-seul-title": b"titre seul title"})
        layout = plan(self.app)
        self.assertEqual(dict(layout.packs), PACKS)
        self.assertNotIn("sans-clip", layout.packs)
        self.assertNotIn("titre-seul", layout.packs)
        self.assertEqual(layout.places["game-titre-seul-title"], "base")
        self.assertIn("game-titre-seul-title", layout.clips_in("base"))

    def test_a_built_in_game_without_clips_is_accepted(self) -> None:
        add_games(self.app, {"sans-clip": "p3"})
        configure(self.app, [*BUILT_IN, "sans-clip"])
        self.assertEqual(built_in_games(self.app), frozenset([*BUILT_IN, "sans-clip"]))
        self.assertEqual(dict(plan(self.app).packs), PACKS)

    def test_no_config(self) -> None:
        (self.app.folder / "play-packs.json").unlink()
        with self.assertRaisesRegex(PackError, "no Google Play version"):
            plan(self.app)

    def test_wrong_config(self) -> None:
        for built_in, message in (
            (["compter", "lire", "absent"], "not in the catalogue: absent"),
            (["compter"], "p2 has 0 built-in games"),
            (["compter", "compter-plus", "lire"], "p1 has 2 built-in games"),
        ):
            with self.subTest(built_in=built_in):
                configure(self.app, built_in)
                with self.assertRaisesRegex(PackError, message):
                    built_in_games(self.app)


class LimitTest(PackTestCase):
    def many(self, packs: int) -> TempApp:
        """A checkout needing exactly `packs` asset packs."""
        games = {f"jeu-{number}": "p1" for number in range(packs + 1)}
        clips = {f"game-{game}-retry-1": game.encode() for game in games}
        return checkout(self.temporary / str(packs), games, clips, ["jeu-0"])

    def names(self, app: TempApp) -> tuple[int, str, str]:
        out, errors = io.StringIO(), io.StringIO()
        with (
            patch.object(sys, "argv", ["play_packs.py", "names", "--app", app.id]),
            patch.object(play_packs, "registry") as fake,
            redirect_stdout(out),
            redirect_stderr(errors),
        ):
            fake.return_value.app.return_value = app
            status = play_packs.main()
        return status, out.getvalue(), errors.getvalue()

    def test_89_packs_pass_quietly(self) -> None:
        status, out, errors = self.names(self.many(89))
        self.assertEqual((status, errors), (0, ""))
        self.assertEqual(out.split(), sorted(f"game_jeu_{number}" for number in range(1, 90)))

    def test_90_packs_warn(self) -> None:
        status, out, errors = self.names(self.many(90))
        self.assertEqual((status, len(out.split())), (0, 90))
        self.assertIn("::warning::90 of Google Play's 100", errors)

    def test_more_than_100_packs_fail(self) -> None:
        self.assertEqual(len(plan(self.many(100)).packs), 100)
        status, out, errors = self.names(self.many(101))
        self.assertEqual((status, out), (1, ""))
        self.assertIn("needs 101 asset packs", errors)


class SplitTest(PackTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.staged = self.temporary / "staged"
        (self.staged / "audio").mkdir(parents=True)
        (self.staged / "games").mkdir()
        (self.staged / "games/catalogue.json").write_bytes(b"catalogue")
        for key, data in CLIPS.items():
            (self.staged / f"audio/{key}.mp3").write_bytes(data)
        self.base, self.packs = self.temporary / "base", self.temporary / "packs"

    def test_split(self) -> None:
        stale = [
            self.base / "audio/stale.mp3",
            self.packs / "game_ecrire/src/main/assets/audio/stale.mp3",
        ]
        for path in stale:
            path.parent.mkdir(parents=True)
            path.write_bytes(b"old")

        split(self.app, self.staged, self.base, self.packs)

        base = files(self.base)
        index = json.loads(base.pop("audio/packs.json"))
        expected = {f"audio/{k}.mp3": d for k, d in CLIPS.items() if k not in IN_PACKS}
        self.assertEqual(base, {**expected, "games/catalogue.json": b"catalogue"})
        self.assertEqual(
            files(self.packs),
            {f"{p}/src/main/assets/audio/{k}.mp3": CLIPS[k] for k, p in IN_PACKS.items()},
        )
        sizes = {
            game: {
                "pack": pack,
                "bytes": sum(len(CLIPS[k]) for k, p in IN_PACKS.items() if p == pack),
            }
            for game, pack in PACKS.items()
        }
        self.assertEqual(index, {"games": sizes})

    def finished_members(self) -> dict[str, bytes]:
        """The members of the app bundle that split's output makes, with bundle_members' manifests."""
        manifests = bundle_members()
        members = {f"base/assets/{name}": data for name, data in files(self.base).items()}
        members["base/manifest/AndroidManifest.xml"] = manifests[
            "base/manifest/AndroidManifest.xml"
        ]
        for folder in self.packs.iterdir():
            for name, data in files(folder / "src/main/assets").items():
                members[f"{folder.name}/assets/{name}"] = data
            members[f"{folder.name}/manifest/AndroidManifest.xml"] = manifests[
                f"{folder.name}/manifest/AndroidManifest.xml"
            ]
        return members

    def test_a_game_without_a_pack_gets_no_folder(self) -> None:
        add_games(self.app, {"sans-clip": "p1", "titre-seul": "p1"})
        write_manifest(self.app, {**CLIPS, "game-titre-seul-title": b"titre seul title"})
        (self.staged / "audio/game-titre-seul-title.mp3").write_bytes(b"titre seul title")

        split(self.app, self.staged, self.base, self.packs)

        self.assertEqual(sorted(p.name for p in self.packs.iterdir()), sorted(PACKS.values()))
        index = json.loads(files(self.base)["audio/packs.json"])
        self.assertEqual(set(index["games"]), set(PACKS))
        self.assertIn("audio/game-titre-seul-title.mp3", files(self.base))
        path = self.temporary / "app.aab"
        with zipfile.ZipFile(path, "w") as archive:
            for name, data in self.finished_members().items():
                archive.writestr(name, data)
        self.assertIn("in 3 packs", check(self.app, path, 7))

    def test_refuses_a_missing_clip(self) -> None:
        (self.staged / "audio/game-ecrire-retry-1.mp3").unlink()
        with self.assertRaisesRegex(PackError, "game-ecrire-retry-1"):
            split(self.app, self.staged, self.base, self.packs)
        self.assertFalse(self.base.exists())

    def test_refuses_an_extra_clip(self) -> None:
        (self.staged / "audio/extra.mp3").write_bytes(b"extra")
        with self.assertRaisesRegex(PackError, "extra"):
            split(self.app, self.staged, self.base, self.packs)
        self.assertFalse(self.base.exists())


class CheckTest(PackTestCase):
    def bundle(self, members: dict[str, bytes]) -> Path:
        path = self.temporary / "app.aab"
        with zipfile.ZipFile(path, "w") as archive:
            for name, data in members.items():
                archive.writestr(name, data)
        return path

    def refuses(self, members: dict[str, bytes], message: str) -> None:
        with self.assertRaisesRegex(PackError, message):
            check(self.app, self.bundle(members), 7)

    def test_accepts_a_right_bundle(self) -> None:
        path = self.bundle(bundle_members())
        self.assertIn("13 clips, each in one place: 9 in the base app", check(self.app, path, 7))
        self.assertIn("in 3 packs", check(self.app, path))

    def test_manifest_elements(self) -> None:
        manifest = node("manifest", {"package": "p" * 200}, node("a", None, node("b")), node("c"))
        self.assertEqual(
            list(manifest_elements(manifest)),
            [("manifest", {"package": "p" * 200}), ("a", {}), ("b", {}), ("c", {})],
        )

    def test_a_java_record(self) -> None:
        members = bundle_members()
        # D8 can leave its stand-in class behind unused, which is harmless.
        members["base/dex/classes.dex"] = dex(RECORD_TAG, "Ljava/lang/Object;")
        check(self.app, self.bundle(members), 7)
        for record in ("Ljava/lang/Record;", RECORD_TAG):
            with self.subTest(record=record):
                members["base/dex/classes2.dex"] = dex("Lapp/Palette;", record)
                self.refuses(members, "classes2.dex has a Java record")
        members["base/dex/classes2.dex"] = b"dex"
        self.refuses(members, "classes2.dex is not a readable .dex file")

    def test_the_app_declares_no_java_record(self) -> None:
        sources = Path(__file__).resolve().parents[1] / "app/src"
        found = [
            str(path.relative_to(sources))
            for path in sources.rglob("*.java")
            if not path.relative_to(sources).parts[0].startswith("test")
            and re.search(
                r"^(?!\s*(?://|\*|/\*)).*\brecord\s+[A-Z]\w*\s*[(<]",
                path.read_text("utf-8"),
                re.MULTILINE,
            )
        ]
        self.assertEqual(found, [], "Write a final class; see RECORD_CLASSES in play_packs.py")

    def test_a_clip_in_two_places(self) -> None:
        members = bundle_members()
        members["game_ecrire/assets/audio/play.mp3"] = CLIPS["play"]
        self.refuses(members, "play is in both base and game_ecrire")

    def test_a_clip_in_no_pack(self) -> None:
        members = bundle_members()
        del members["game_ecrire/assets/audio/game-ecrire-retry-1.mp3"]
        self.refuses(members, "1 clips are in no pack.*game-ecrire-retry-1")

    def test_a_clip_in_the_wrong_pack(self) -> None:
        members = bundle_members()
        data = members.pop("game_ecrire/assets/audio/game-ecrire-retry-1.mp3")
        members["game_ancien/assets/audio/game-ecrire-retry-1.mp3"] = data
        self.refuses(members, "belongs in game_ecrire")

    def test_changed_bytes(self) -> None:
        members = bundle_members()
        members["base/assets/audio/play.mp3"] = b"other"
        self.refuses(members, "not the approved recording")

    def test_an_extra_or_missing_module(self) -> None:
        extra = bundle_members()
        extra["game_other/manifest/AndroidManifest.xml"] = node("manifest")
        self.refuses(extra, "unexpected or missing packs.*game_other")
        missing = bundle_members()
        del missing["game_ecrire/manifest/AndroidManifest.xml"]
        self.refuses(missing, "unexpected or missing packs.*game_ecrire")

    def test_a_pack_that_is_not_on_demand(self) -> None:
        members = bundle_members()
        members["game_ecrire/manifest/AndroidManifest.xml"] = node(
            "manifest", None, node("install-time")
        )
        self.refuses(members, "game_ecrire is not downloaded on demand")

    def test_wrong_identity(self) -> None:
        for attributes, message in (
            ({"package": PACKAGE, "versionCode": "8"}, "versionCode 8"),
            (
                {"package": "be.hershalpandya.appforkids.testapp", "versionCode": "7"},
                "it is the app be.hershalpandya.appforkids.testapp",
            ),
        ):
            with self.subTest(message=message):
                members = bundle_members()
                members["base/manifest/AndroidManifest.xml"] = node("manifest", attributes)
                self.refuses(members, message)

    def test_wrong_index(self) -> None:
        right = json.loads(bundle_members()["base/assets/audio/packs.json"])
        for game in right["games"].values():
            game["bytes"] += 1
        empty: dict[str, object] = {"games": {}}
        for index in (empty, right):
            with self.subTest(index=index):
                members = bundle_members()
                members["base/assets/audio/packs.json"] = json.dumps(index).encode()
                self.refuses(members, "does not match the packs")


class CheckoutTest(unittest.TestCase):
    def test_petits_pas(self) -> None:
        app = registry().app("petits-pas")
        layout = plan(app)
        self.assertEqual(set(layout.places), set(approved_clips(app)))
        self.assertLessEqual(set(layout.places.values()), {"base", *layout.packs.values()})
        self.assertEqual(len(set(layout.packs.values())), len(layout.packs))
        self.assertLessEqual(len(layout.packs), play_packs.PACK_LIMIT)
        games = app.assets / "games"
        catalogue = json.loads((games / "catalogue.json").read_text(encoding="utf-8"))["games"]
        years = {}
        for name in catalogue:
            game = json.loads((games / name).read_text(encoding="utf-8"))
            years[game["id"]] = game["year"]
        built_in = built_in_games(app)
        # A game from P4 may have no clips, and then it has no pack.
        ids = game_ids(app)
        recorded = {
            bundle_of(clip, ids) for clip in approved_clips(app) if not clip.endswith("-title")
        }
        expected = {
            game for game, year in years.items() if year not in app.upper_grades or game in recorded
        }
        self.assertEqual(expected - built_in - set(layout.packs), set())
        self.assertEqual(built_in & set(layout.packs), set())


if __name__ == "__main__":
    unittest.main()
