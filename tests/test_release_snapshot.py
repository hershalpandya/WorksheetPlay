"""Snapshots bind game content and the game-specific assets used by the app."""

import base64
import copy
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import patch
from zipfile import ZipFile

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from app_registry import AppProfile  # noqa: E402
from release import (  # noqa: E402
    ReleaseError,
    approve_opened,
    check_archive_media,
    context_for,
    encoded,
    package_catalogue,
    read_json,
)
from release_snapshot import capture, stage_media, verify, verify_preview_apk  # noqa: E402


class ReleaseSnapshotTest(unittest.TestCase):
    def setUp(self) -> None:
        self.context = context_for("petits-pas")
        self.game = read_json(self.context.app.assets / "games/les-mots-de-meme-sens.json")

    def test_archived_media_is_locked_to_original_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archives = root / "archives"
            source = root / "source"
            output = root / "output"
            archives.mkdir()
            (source / "audio").mkdir(parents=True)
            (output / "audio").mkdir(parents=True)
            (archives / "game@1.json").write_bytes(encoded({"presentation": {"clip": "old"}}))
            (archives / "media-sha256.json").write_bytes(
                encoded({"audio/old.mp3": hashlib.sha256(b"original").hexdigest()})
            )
            original = source / "audio/old.mp3"
            staged = output / "audio/old.mp3"
            original.write_bytes(b"original")
            staged.write_bytes(b"original")
            app = cast(AppProfile, SimpleNamespace(assets=source))
            check_archive_media(archives, output, app)
            for path in (original, staged):
                path.write_bytes(b"replacement")
                with self.assertRaisesRegex(ReleaseError, "unchanged media"):
                    check_archive_media(archives, output, app)
                path.write_bytes(b"original")

    def test_the_app_gets_only_the_words_of_each_clip(self) -> None:
        # The app parses this file at every launch: with the approvals it was 12 MB, and a launch
        # ran out of memory.
        entry = {
            "text": "Bonjour à tous",
            "settings": {"voice": "Kore"},
            "approval": {"by": "A parent", "sha256": "0" * 64},
        }
        checked: list[dict[str, Any]] = []
        with tempfile.TemporaryDirectory() as directory:
            source, output = Path(directory) / "source", Path(directory) / "output"
            (source / "audio").mkdir(parents=True)
            (source / "audio/manifest.json").write_bytes(
                encoded({"clips": {"hello": entry}, "required": {"hello": entry["text"]}})
            )
            app = cast(AppProfile, SimpleNamespace(id="petits-pas", assets=source))
            with patch(
                "read_aloud.check",
                lambda audio, _: checked.append(read_json(audio / "manifest.json")),
            ):
                stage_media(output, app, [])
            packaged = read_json(output / "audio/manifest.json")
        self.assertEqual(packaged, {"clips": {"hello": {"text": "Bonjour à tous"}}})
        self.assertEqual(checked[0]["clips"]["hello"], entry, "the approvals are still checked")

    def test_snapshot_contains_explicit_and_implicit_assets(self) -> None:
        snapshot = capture(self.game, self.context.vocabulary)
        content = verify(snapshot, "petits-pas")
        self.assertIn("Français", content["classification"])
        self.assertTrue(content["assets"]["art/games/les-mots-de-meme-sens.webp"])
        self.assertTrue(content["assets"]["audio/game-les-mots-de-meme-sens-title.mp3"])
        self.assertTrue(content["assets"]["audio/game-les-mots-de-meme-sens-variation-audio-1.mp3"])
        self.assertIn("approval", content["audioEntries"]["game-les-mots-de-meme-sens-title"])
        self.assertEqual(snapshot, capture(self.game, self.context.vocabulary))

    def test_counting_stars_include_shared_art(self) -> None:
        game = read_json(self.context.app.assets / "games/compter-les-etoiles.json")
        snapshot = capture(game, self.context.vocabulary)
        self.assertTrue(snapshot["snapshot"]["assets"]["art/argile/star.webp"])

    def test_changed_game_changes_fingerprint(self) -> None:
        original = capture(self.game, self.context.vocabulary)
        changed = copy.deepcopy(self.game)
        changed["pairs"][0]["left"] = "joyeux"
        self.assertNotEqual(original["sha256"], capture(changed, self.context.vocabulary)["sha256"])

    def test_preview_apk_must_contain_the_captured_bytes(self) -> None:
        snapshot = capture(self.game, self.context.vocabulary)
        content = snapshot["snapshot"]
        with tempfile.TemporaryDirectory() as directory:
            apk = Path(directory) / "preview.apk"

            def write_apk(changed_asset: str | None) -> None:
                with ZipFile(apk, "w") as archive:
                    assets = self.context.app.assets
                    archive.write(assets / "audio/manifest.json", "assets/audio/manifest.json")
                    for name, value in content["assets"].items():
                        if value is None:
                            continue
                        if name.startswith("art/"):
                            path = REPO / "app/src/main/assets" / name
                        else:
                            path = assets / name
                        if name == changed_asset:
                            archive.writestr("assets/" + name, b"different asset")
                        else:
                            archive.write(path, "assets/" + name)

            write_apk(None)
            verify_preview_apk(snapshot, self.context.vocabulary, apk)
            for name in ("art/games/les-mots-de-meme-sens.webp", "classification-v1.json"):
                with self.subTest(asset=name):
                    write_apk(name)
                    with self.assertRaisesRegex(ReleaseError, "different asset bytes"):
                        verify_preview_apk(snapshot, self.context.vocabulary, apk)

    def test_approval_is_idempotent_and_packages_frozen_content(self) -> None:
        self.game["app"] = "petits-pas"
        snapshot = capture(self.game, self.context.vocabulary)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            preview = root / "opened.json"
            preview.write_bytes(encoded({"openedPreview": snapshot}))
            store = root / "approved"
            with self.assertRaisesRegex(ReleaseError, "exact fingerprint"):
                approve_opened(store, preview, "wrong", self.context)
            self.assertFalse(store.exists())
            for _ in range(2):
                approve_opened(store, preview, snapshot["sha256"], self.context)
            preview.unlink()
            self.game["title"] = "Modified working draft"
            selection = root / "selection.json"
            selection.write_bytes(
                encoded(
                    {
                        "app": "petits-pas",
                        "store": str(store),
                        "games": [f"les-mots-de-meme-sens@{self.game['revision']}"],
                    }
                )
            )
            output = root / "assets"
            package_catalogue(output, selection, self.context)
            frozen = snapshot["snapshot"]
            self.assertEqual(read_json(output / "games/les-mots-de-meme-sens.json"), frozen["game"])
            for name, value in frozen["assets"].items():
                if value is not None:
                    self.assertEqual((output / name).read_bytes(), base64.b64decode(value))

    def test_tampering_and_wrong_app_are_rejected(self) -> None:
        snapshot = capture(self.game, self.context.vocabulary)
        with self.assertRaisesRegex(ReleaseError, "different app"):
            verify(snapshot, "proef-app")
        snapshot["snapshot"]["classification"] = "changed"
        with self.assertRaisesRegex(ReleaseError, "fingerprint"):
            verify(snapshot, "petits-pas")


if __name__ == "__main__":
    unittest.main()
