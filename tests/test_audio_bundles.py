"""Check the recording bundles: packing, the lock, pull, push and check."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import audio_bundles
from app_registry import AppProfile
from audio_bundles import Asset, BundleError, Entry, GitHubRelease, Lock
from git_env import without_git_variables

CLIPS = {
    "play": b"shared play",
    "game-over": b"shared game over",
    "game-compter-title": b"compter title",
    "game-compter-plus-title": b"compter plus title",
    "game-ancien-retry-1": b"archived only",
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class TempApp(AppProfile):
    """Petits Pas in a throwaway checkout."""

    root: Path = Path()

    @property
    def folder(self) -> Path:
        return self.root


def checkout(root: Path, clips: dict[str, bytes] = CLIPS, *, audio: bool = True) -> TempApp:
    app = TempApp("petits-pas", "Petits Pas", "be.example", "fr-BE", "fwb", ("p1",), (), root=root)
    games = app.assets / "games"
    games.mkdir(parents=True)
    (games / "catalogue.json").write_text('{"games": []}')
    for game in ("compter", "compter-plus"):
        (games / f"{game}.json").write_text(json.dumps({"id": game}))
    archives = app.assets / "game-archives"
    archives.mkdir()
    (archives / "ancien@1.json").write_text('{"id": "ancien"}')
    (app.assets / "audio").mkdir()
    write_manifest(app, clips)
    if audio:
        for key, data in clips.items():
            clip(app, key).write_bytes(data)
    return app


def write_manifest(app: AppProfile, clips: dict[str, bytes]) -> None:
    manifest = {"clips": {key: {"approval": {"sha256": digest(d)}} for key, d in clips.items()}}
    (app.assets / "audio/manifest.json").write_text(json.dumps(manifest))


def clip(app: AppProfile, key: str) -> Path:
    return app.assets / "audio" / f"{key}.mp3"


def clips_on_disk(app: AppProfile) -> dict[str, bytes]:
    return {path.stem: path.read_bytes() for path in (app.assets / "audio").glob("*.mp3")}


class Server(ThreadingHTTPServer):
    """A release's download URL: serves `files`, and can cut a download short."""

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.files: dict[str, bytes] = {}
        self.requests: list[str] = []
        self.truncate = 0
        self.errors: list[int] = []
        self.gate: threading.Barrier | None = None

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}/"


class Handler(BaseHTTPRequestHandler):
    server: Server

    def do_GET(self) -> None:
        name = self.path.removeprefix("/")
        self.server.requests.append(name)
        if self.headers.get("Authorization"):
            self.send_error(400)
            return
        if self.server.errors:
            self.send_error(self.server.errors.pop())
            return
        data = self.server.files.get(name)
        if data is None:
            self.send_error(404)
            return
        if self.server.gate:
            self.server.gate.wait(timeout=10)
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.server.truncate:
            self.server.truncate -= 1
            data = data[: len(data) // 2]
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        pass


class FakeRelease(GitHubRelease):
    def __init__(self, server: Server) -> None:
        super().__init__()
        self.server = server
        self.base = server.base
        self.exists = False
        self.uploads: list[str] = []
        self.listed: dict[str, Asset] = {}
        self.upload_error: str | None = None
        self.stored: bytes | None = None

    def assets(self) -> dict[str, Asset] | None:
        return dict(self.listed) if self.exists else None

    def create(self) -> None:
        self.exists = True

    def upload(self, path: Path) -> None:
        assert path.name not in self.listed, "a published bundle was overwritten"
        data = path.read_bytes() if self.stored is None else self.stored
        if self.upload_error != "lost":
            self.uploads.append(path.name)
            self.server.files[path.name] = data
            self.listed[path.name] = Asset(len(data), "uploaded", f"sha256:{digest(data)}")
        if self.upload_error:
            raise BundleError("upload failed")


class BundleTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.temporary = Path(temporary.name)
        # pull reads the committed lock with git, and MergeTest commits: never in this repository.
        environment = patch.dict(os.environ, without_git_variables(os.environ), clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        self.cache = self.temporary / "cache"
        self.app = checkout(self.temporary / "first")
        for target, value in (("RETRY_SECONDS", 0), ("TIMEOUT_SECONDS", 10)):
            patcher = patch.object(audio_bundles, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        quiet = redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    @contextmanager
    def server(self) -> Iterator[Server]:
        server = Server()
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()
            server.server_close()

    def publish(self, server: Server, app: AppProfile | None = None) -> FakeRelease:
        release = FakeRelease(server)
        audio_bundles.push(app or self.app, release, self.temporary / "publisher")
        return release

    def fresh(self, name: str = "second") -> TempApp:
        """Another checkout of the same commit, before pull."""
        app = checkout(self.temporary / name, audio=False)
        audio_bundles.lock_path(app).write_bytes(audio_bundles.lock_path(self.app).read_bytes())
        return app

    def pull(self, app: AppProfile, server: Server) -> None:
        audio_bundles.pull(app, self.cache, server.base)

    def parts(self) -> list[Path]:
        return list(self.temporary.rglob("*.part"))


class PackingTest(BundleTestCase):
    def test_bundle_rule_takes_longest_known_game(self) -> None:
        ids = audio_bundles.game_ids(self.app)
        self.assertEqual(["compter-plus", "compter", "ancien"], ids)
        bundles = {key: audio_bundles.bundle_of(key, ids) for key in CLIPS}
        self.assertEqual(
            {
                "play": "shared",
                "game-over": "shared",
                "game-compter-title": "compter",
                "game-compter-plus-title": "compter-plus",
                "game-ancien-retry-1": "ancien",
            },
            bundles,
        )

    def test_names_and_bytes_are_fixed(self) -> None:
        packed = audio_bundles.pack(self.app)
        self.assertEqual(packed, audio_bundles.pack(checkout(self.temporary / "other")))
        self.assertEqual(
            ["ancien", "compter", "compter-plus", "shared"],
            [name.split("--")[1] for name in packed],
        )
        for name, data in packed.items():
            self.assertEqual(f"{digest(data)[:16]}.zip", name.split("--")[2])

    def test_zip_is_readable_stored_and_pinned(self) -> None:
        data = audio_bundles.zip_bytes({"b.mp3": b"two", "a.mp3": b"one"})
        self.assertEqual(data, audio_bundles.zip_bytes({"a.mp3": b"one", "b.mp3": b"two"}))
        # Any change to these bytes renames every published bundle.
        self.assertEqual(
            "a06f81e622d5d9fa", digest(audio_bundles.zip_bytes({"a.mp3": b"one"}))[:16]
        )
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(["a.mp3", "b.mp3"], archive.namelist())
            info = archive.getinfo("a.mp3")
            self.assertEqual((1980, 1, 1, 0, 0, 0), info.date_time)
            self.assertEqual(0o100644, info.external_attr >> 16)
        self.assertEqual({"a": b"one", "b": b"two"}, audio_bundles.unzip("x", data))

    def test_invalid_game_id(self) -> None:
        for content in ('{"id": "shared"}', '{"id": "../x"}', "[]"):
            (self.app.assets / "games/bad.json").write_text(content)
            with self.assertRaisesRegex(BundleError, "invalid game id"):
                audio_bundles.game_ids(self.app)

    def test_invalid_manifest(self) -> None:
        manifest = self.app.assets / "audio/manifest.json"
        for content in ("{}", '{"clips": {"a": {}}}', '{"clips": {"../a": {"approval": {}}}}'):
            manifest.write_text(content)
            with self.assertRaisesRegex(BundleError, "expected"):
                audio_bundles.approved_clips(self.app)


def unsafe_zip(name: str, compression: int = zipfile.ZIP_STORED) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression) as archive:
        archive.writestr(name, b"x" * 100)
    return out.getvalue()


class UnzipTest(unittest.TestCase):
    def test_unsafe_names(self) -> None:
        for name in ("../a.mp3", "/a.mp3", "d/a.mp3", "a..mp3", "A.mp3", "a.txt", "a\\b.mp3"):
            with self.subTest(name), self.assertRaisesRegex(BundleError, "unsafe member name"):
                audio_bundles.unzip("x.zip", unsafe_zip(name))

    def test_name_hidden_behind_nul(self) -> None:
        data = audio_bundles.zip_bytes({"a.mp3": b"x"}).replace(b"a.mp3", b"a\x00mp3")
        with self.assertRaisesRegex(BundleError, "unsafe member name"):
            audio_bundles.unzip("x.zip", data)

    def test_compressed_member(self) -> None:
        with self.assertRaisesRegex(BundleError, "is compressed"):
            audio_bundles.unzip("x.zip", unsafe_zip("a.mp3", zipfile.ZIP_DEFLATED))

    def test_oversized_member(self) -> None:
        data = bytearray(audio_bundles.zip_bytes({"a.mp3": b"x"}))
        central = data.index(b"PK\x01\x02")
        data[central + 20 : central + 28] = (10**9).to_bytes(4, "little") * 2
        with self.assertRaisesRegex(BundleError, "larger than the bundle"):
            audio_bundles.unzip("x.zip", bytes(data))

    def test_duplicate_member(self) -> None:
        data = audio_bundles.zip_bytes({"a.mp3": b"x", "b.mp3": b"y"}).replace(b"b.mp3", b"a.mp3")
        with self.assertRaisesRegex(BundleError, "twice"):
            audio_bundles.unzip("x.zip", data)

    def test_not_a_zip(self) -> None:
        with self.assertRaisesRegex(BundleError, "not a readable zip"):
            audio_bundles.unzip("x.zip", b"<html>")


class LockTest(BundleTestCase):
    def test_missing_lock_names_push(self) -> None:
        with self.assertRaisesRegex(BundleError, "audio_bundles.py push --app petits-pas"):
            audio_bundles.check(self.app)

    def test_invalid_locks(self) -> None:
        sha = "a" * 64
        name = f"petits-pas--shared--{sha[:16]}.zip"
        entry = {"sha256": sha, "size": 1}

        def locked(bundles: Any, release: str = "recordings") -> str:
            return json.dumps({"release": release, "bundles": bundles})

        invalid = [
            "{}",
            locked({name: entry}, "v1"),
            locked([]),
            locked({"../" + name: entry}),
            locked({name: {"sha256": "b" * 64, "size": 1}}),
            locked({name: {"sha256": sha, "size": 0}}),
            locked({name: {"sha256": sha, "size": True}}),
            locked({name: {"sha256": sha, "size": 10**12}}),
            locked({name: None}),
            locked({name: entry, f"petits-pas--shared--{'b' * 16}.zip": {**entry}}),
            locked(
                {name: entry, f"petits-pas--shared--{'b' * 16}.zip": {**entry, "sha256": "b" * 64}}
            ),
        ]
        for content in invalid:
            audio_bundles.lock_path(self.app).write_text(content)
            with self.subTest(content), self.assertRaises(BundleError):
                audio_bundles.read_lock(self.app)

    def test_round_trip(self) -> None:
        sha = "a" * 64
        lock = Lock("recordings", {f"petits-pas--shared--{sha[:16]}.zip": Entry(sha, 3)})
        audio_bundles.write_lock(self.app, lock)
        self.assertEqual(lock, audio_bundles.read_lock(self.app))


class PullTest(BundleTestCase):
    def test_pull_restores_every_byte_and_downloads_once(self) -> None:
        with self.server() as server:
            self.publish(server)
            second, third = self.fresh(), self.fresh("third")
            self.pull(second, server)
            self.assertEqual(CLIPS, clips_on_disk(second))
            self.assertEqual(4, len(server.requests))
            self.pull(third, server)
            self.assertEqual(4, len(server.requests))
            self.assertEqual(CLIPS, clips_on_disk(third))
        self.assertEqual(len(CLIPS), audio_bundles.check(third))
        self.assertEqual([], self.parts())

    def test_tampered_download_is_refused(self) -> None:
        with self.server() as server:
            self.publish(server)
            for name, data in server.files.items():
                server.files[name] = data[:-1] + bytes([data[-1] ^ 1])
            second = self.fresh()
            with self.assertRaisesRegex(BundleError, "does not match its SHA-256"):
                self.pull(second, server)
            server.files = dict.fromkeys(server.files, b"x" * 100_000)
            with self.assertRaisesRegex(BundleError, "bytes instead of"):
                self.pull(second, server)
        self.assertEqual({}, clips_on_disk(second))
        self.assertEqual([], list(self.cache.glob("*.zip")))

    def test_tampered_cache_is_downloaded_again(self) -> None:
        with self.server() as server:
            self.publish(server)
            self.pull(self.fresh(), server)
            damaged = sorted(self.cache.glob("*.zip"))[0]
            damaged.write_bytes(b"0" * damaged.stat().st_size)
            self.pull(self.fresh("third"), server)
            self.assertEqual(5, len(server.requests))
            self.assertEqual(server.files[damaged.name], damaged.read_bytes())

    def test_interrupted_download_is_retried_then_reported(self) -> None:
        with self.server() as server:
            self.publish(server)
            second = self.fresh()
            server.truncate = 1000
            with self.assertRaisesRegex(BundleError, "Could not download"):
                self.pull(second, server)
            self.assertEqual([], list(self.cache.glob("*.zip")))
            self.assertEqual({}, clips_on_disk(second))
            server.truncate = 1
            self.pull(second, server)
        self.assertEqual(CLIPS, clips_on_disk(second))
        self.assertEqual([], self.parts())

    def test_server_errors_are_retried_but_missing_files_are_not(self) -> None:
        with self.server() as server:
            self.publish(server)
            server.errors = [503]
            self.pull(self.fresh(), server)
            server.files.clear()
            server.requests.clear()
            for path in self.cache.glob("*.zip"):
                path.unlink()
            with self.assertRaisesRegex(BundleError, "HTTP 404"):
                self.pull(self.fresh("third"), server)
            self.assertEqual(len(server.requests), len(set(server.requests)))

    def test_interrupted_write_leaves_nothing_behind(self) -> None:
        target = self.temporary / "bundle.zip"
        interrupted = patch.object(Path, "replace", side_effect=KeyboardInterrupt)
        with interrupted, self.assertRaises(KeyboardInterrupt):
            audio_bundles.write_atomically(target, b"data")
        self.assertFalse(target.exists())
        self.assertEqual([], self.parts())

    def test_replace_refused_by_windows(self) -> None:
        entry = Entry(digest(b"data"), 4)

        def refused(path: Path, data: bytes) -> None:
            path.write_bytes(data)
            raise PermissionError

        with (
            patch.object(audio_bundles, "download", return_value=b"data"),
            patch.object(audio_bundles, "write_atomically", refused),
        ):
            result = audio_bundles.fetch("a.zip", entry, "", self.temporary)
            self.assertEqual((b"data", True), result)
        with (
            patch.object(audio_bundles, "download", return_value=b"data"),
            patch.object(audio_bundles, "write_atomically", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            audio_bundles.fetch("b.zip", entry, "", self.temporary)

    def test_two_pulls_at_once(self) -> None:
        with self.server() as server:
            self.publish(server)
            for apps in (
                [self.fresh(), self.fresh("third")],
                [self.fresh("same")] * 2,
            ):
                for path in self.cache.glob("*.zip"):
                    path.unlink()
                # No download answers until both pulls have asked, so they really overlap.
                server.gate = threading.Barrier(8)
                with ThreadPoolExecutor(2) as pool:
                    list(pool.map(lambda app: self.pull(app, server), apps))
                for app in apps:
                    self.assertEqual(CLIPS, clips_on_disk(app))
                    audio_bundles.check(app)
        self.assertEqual([], self.parts())

    def test_stale_and_changed_clips_are_set_aside(self) -> None:
        with self.server() as server:
            self.publish(server)
            second = self.fresh()
            self.pull(second, server)
            clip(second, "play").write_bytes(b"an unpushed take")
            clip(second, "stale").write_bytes(b"from another branch")
            clip(second, "copy").write_bytes(CLIPS["play"])
            self.pull(second, server)
        self.assertEqual(CLIPS, clips_on_disk(second))
        kept = {path.read_bytes() for path in (self.cache / "replaced/petits-pas").iterdir()}
        self.assertEqual({b"an unpushed take", b"from another branch"}, kept)

    def test_unpushed_recording_is_never_removed(self) -> None:
        with self.server() as server:
            self.publish(server)
            added = CLIPS | {"new": b"just recorded"}
            write_manifest(self.app, added)
            clip(self.app, "new").write_bytes(added["new"])
            said = io.StringIO()
            with redirect_stdout(said):
                self.pull(self.app, server)
            self.assertRegex(said.getvalue(), "does not list 1 .new.*\n.*push")
            with self.assertRaisesRegex(BundleError, "out of date"):
                audio_bundles.check(self.app)
            self.assertEqual(added, clips_on_disk(self.app))
            second = self.fresh()
            write_manifest(second, added)
            with self.assertRaisesRegex(BundleError, "approved recording of 1 .new.*\n.*push"):
                self.pull(second, server)
            self.assertEqual(CLIPS, clips_on_disk(second))

    def test_abandoned_parts_are_removed_but_recent_ones_kept(self) -> None:
        self.cache.mkdir()
        old, recent = self.cache / ".recording-old.part", self.cache / ".recording-new.part"
        old.write_bytes(b"")
        recent.write_bytes(b"")
        os.utime(old, (0, 0))
        audio_bundles.remove_abandoned_parts(self.cache)
        self.assertEqual([recent], list(self.cache.iterdir()))


class CheckTest(BundleTestCase):
    def setUp(self) -> None:
        super().setUp()
        with self.server() as server:
            self.publish(server)

    def test_matching_clips_pass_without_a_network(self) -> None:
        with patch("urllib.request.urlopen", side_effect=AssertionError):
            self.assertEqual(len(CLIPS), audio_bundles.check(self.app))

    def assert_fails(self, pattern: str) -> None:
        with self.assertRaisesRegex(BundleError, pattern):
            audio_bundles.check(self.app)

    def test_changed_clip(self) -> None:
        clip(self.app, "play").write_bytes(b"changed")
        self.assert_fails("changed: 1 .play.(?s:.*)audio_bundles.py pull")

    def test_missing_clip(self) -> None:
        clip(self.app, "play").unlink()
        self.assert_fails("missing: 1 .play.(?s:.*)audio_bundles.py pull")

    def test_extra_clip(self) -> None:
        clip(self.app, "extra").write_bytes(b"x")
        self.assert_fails("not approved: 1 .extra.(?s:.*)audio_bundles.py pull")

    def test_no_audio_at_all(self) -> None:
        for path in (self.app.assets / "audio").glob("*.mp3"):
            path.unlink()
        self.assert_fails(r"missing: 5 (?s:.*)audio_bundles.py pull")

    def test_unpushed_recording_passes_a_build_check_only(self) -> None:
        write_manifest(self.app, CLIPS | {"new": b"just recorded"})
        clip(self.app, "new").write_bytes(b"just recorded")
        self.assert_fails("out of date")
        self.assertEqual(len(CLIPS) + 1, audio_bundles.check(self.app, unpushed_ok=True))
        clip(self.app, "new").unlink()
        with self.assertRaisesRegex(BundleError, "missing: 1 .new.(?s:.*)pull"):
            audio_bundles.check(self.app, unpushed_ok=True)

    def test_recordings_without_a_lock_fail(self) -> None:
        audio_bundles.lock_path(self.app).unlink()
        for unpushed_ok in (False, True):
            with self.assertRaisesRegex(BundleError, "is missing. Run: .*push --app petits-pas"):
                audio_bundles.check(self.app, unpushed_ok=unpushed_ok)

    def test_app_without_recordings_needs_no_lock(self) -> None:
        app = checkout(self.temporary / "silent", {})
        self.assertEqual(0, audio_bundles.check(app))
        audio_bundles.pull(app, self.cache)
        with self.server() as server:
            release = FakeRelease(server)
            audio_bundles.push(app, release, self.cache)
        self.assertFalse(release.exists)
        self.assertFalse(audio_bundles.lock_path(app).exists())
        clip(app, "stray").write_bytes(b"x")
        with self.assertRaisesRegex(BundleError, "is missing"):
            audio_bundles.check(app)

    def test_command_names_windows_python(self) -> None:
        with patch.object(sys, "platform", "win32"):
            self.assertTrue(audio_bundles.command("pull", self.app).startswith("python scripts/"))

    def test_stale_lock(self) -> None:
        (self.app.assets / "games/compter.json").write_text('{"id": "renamed"}')
        self.assert_fails("out of date for: 2 .compter, shared.(?s:.*)audio_bundles.py push")


class MergeTest(BundleTestCase):
    """Two branches each add a game and a shared sound, so both change the shared bundle."""

    def git(self, *arguments: str, check: bool = True) -> None:
        identity = ("-c", "user.name=t", "-c", "user.email=t@example.org")
        subprocess.run(
            ["git", "-C", str(self.repo), *identity, *arguments], check=check, capture_output=True
        )

    def commit_game(self, release: FakeRelease, game: str) -> dict[str, bytes]:
        """Record a game and a shared sound on a branch of the base commit, push and commit."""
        self.git("checkout", "-q", "-b", game, "base")
        clips_on_base = {path.stem for path in (self.merged.assets / "audio").glob("*.mp3")}
        for key in clips_on_base - CLIPS.keys():
            clip(self.merged, key).unlink()
        added = {f"game-{game}-title": f"{game} title".encode(), f"said-{game}": game.encode()}
        (self.merged.assets / f"games/{game}.json").write_text(json.dumps({"id": game}))
        write_manifest(self.merged, CLIPS | added)
        for key, data in added.items():
            clip(self.merged, key).write_bytes(data)
        audio_bundles.push(self.merged, release, self.cache)
        self.git("add", "-A")
        self.git("commit", "-qm", game)
        return added

    def merge(self, side: str, same_computer: bool) -> None:
        self.repo = self.temporary / f"{side}-{same_computer}"
        self.merged = checkout(self.repo)
        self.cache = self.temporary / f"cache-{side}-{same_computer}"
        (self.repo / ".gitignore").write_text("*.mp3\n")
        lock = audio_bundles.lock_path(self.merged)
        with self.server() as server:
            release = self.publish(server, self.merged)
            self.git("init", "-q")
            self.git("add", "-A")
            self.git("commit", "-qm", "base")
            self.git("branch", "-m", "base")
            theirs = self.commit_game(release, "lire")
            ours = self.commit_game(release, "heure")
            self.git("merge", "lire", check=False)
            # Resolve: keep both sides' clips in the manifest, and one side of the lock.
            everything = CLIPS | theirs | ours
            write_manifest(self.merged, everything)
            self.git("checkout", f"--{side}", "--", str(lock.relative_to(self.repo)))
            if not same_computer:
                for path in (self.merged.assets / "audio").glob("*.mp3"):
                    path.unlink()
                self.cache = self.temporary / f"other-{side}"
            self.pull(self.merged, server)
            self.assertEqual(everything, clips_on_disk(self.merged))
            self.assertFalse((self.cache / "replaced").exists())
            audio_bundles.push(self.merged, release, self.cache)
            audio_bundles.check(self.merged)
            fresh = checkout(self.temporary / f"fresh-{side}-{same_computer}", audio=False)
            write_manifest(fresh, everything)
            for game in ("lire", "heure"):
                (fresh.assets / f"games/{game}.json").write_text(json.dumps({"id": game}))
            audio_bundles.lock_path(fresh).write_bytes(lock.read_bytes())
            audio_bundles.pull(fresh, self.temporary / f"empty-{side}-{same_computer}", server.base)
            self.assertEqual(everything, clips_on_disk(fresh))

    def test_no_recording_is_lost_whichever_side_of_the_lock_is_kept(self) -> None:
        for side in ("ours", "theirs"):
            for same_computer in (True, False):
                with self.subTest(side=side, same_computer=same_computer):
                    self.merge(side, same_computer)


class PushTest(BundleTestCase):
    def test_improving_a_game_uploads_its_bundle_again_and_keeps_the_old_ones(self) -> None:
        with self.server() as server:
            release = self.publish(server)
            published = set(server.files)
            for take in (b"improved", b"retaken later"):
                release.uploads.clear()
                write_manifest(self.app, CLIPS | {"game-compter-title": take})
                clip(self.app, "game-compter-title").write_bytes(take)
                audio_bundles.push(self.app, release, self.cache)
                self.assertEqual(["compter"], [name.split("--")[1] for name in release.uploads])
                self.assertLess(published, set(server.files))
                published = set(server.files)
        audio_bundles.check(self.app)

    def test_moving_a_game_to_another_year_uploads_nothing(self) -> None:
        with self.server() as server:
            release = self.publish(server)
            lock = audio_bundles.lock_path(self.app).read_bytes()
            release.uploads.clear()
            game = self.app.assets / "games/compter.json"
            (self.app.assets / "game-archives/compter@1.json").write_bytes(game.read_bytes())
            game.write_text(json.dumps({"id": "compter", "revision": 2, "grade": "p2"}))
            audio_bundles.push(self.app, release, self.cache)
        self.assertEqual([], release.uploads)
        self.assertEqual(lock, audio_bundles.lock_path(self.app).read_bytes())

    def test_push_uploads_only_changes_and_keeps_old_bundles(self) -> None:
        with self.server() as server:
            release = self.publish(server)
            first = sorted(release.uploads)
            self.assertEqual(4, len(first))
            release.uploads.clear()
            audio_bundles.push(self.app, release, self.cache)
            self.assertEqual([], release.uploads)
            write_manifest(self.app, CLIPS | {"play": b"new take"})
            clip(self.app, "play").write_bytes(b"new take")
            audio_bundles.push(self.app, release, self.cache)
            self.assertEqual(["shared"], [name.split("--")[1] for name in release.uploads])
            self.assertTrue(set(first) <= set(server.files))
        audio_bundles.check(self.app)

    def test_push_refuses_clips_that_are_not_the_manifests(self) -> None:
        clip(self.app, "play").unlink()
        with self.server() as server, self.assertRaisesRegex(BundleError, "missing"):
            self.publish(server)
        self.assertFalse(audio_bundles.lock_path(self.app).exists())

    def assert_push_fails(self, release: FakeRelease, pattern: str) -> None:
        with self.assertRaisesRegex(BundleError, pattern):
            audio_bundles.push(self.app, release, self.cache)
        self.assertFalse(audio_bundles.lock_path(self.app).exists())

    def test_failed_and_corrupted_uploads_leave_the_lock_alone(self) -> None:
        with self.server() as server:
            release = FakeRelease(server)
            release.upload_error = "lost"
            self.assert_push_fails(release, "upload failed")
            release.upload_error, release.stored = None, b"garbled"
            self.assert_push_fails(release, "differs from the packed bundle")

    def test_upload_won_by_another_session(self) -> None:
        with self.server() as server:
            release = FakeRelease(server)
            release.upload_error = "duplicate"
            audio_bundles.push(self.app, release, self.cache)
        audio_bundles.check(self.app)

    def test_file_limit(self) -> None:
        with self.server() as server:
            release = FakeRelease(server)
            release.exists = True
            release.listed = {f"old-{i}": Asset(1, "uploaded", None) for i in range(997)}
            self.assert_push_fails(release, "limit is 1000")
            for name in list(release.listed)[:100]:
                del release.listed[name]
            warning = io.StringIO()
            with redirect_stderr(warning):
                audio_bundles.push(self.app, release, self.cache)
        self.assertIn("901 of 1000", warning.getvalue())

    def test_count_warns_when_nearly_full(self) -> None:
        with self.server() as server:
            release = FakeRelease(server)
            with self.assertRaisesRegex(BundleError, "no release"):
                audio_bundles.count(release)
            release.exists = True
            for files, warned in ((899, False), (900, True)):
                release.listed = {str(i): Asset(1, "uploaded", None) for i in range(files)}
                warning = io.StringIO()
                with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}), redirect_stderr(warning):
                    audio_bundles.count(release)
                self.assertEqual(warned, warning.getvalue().startswith("::warning::Release"))

    def test_verify_asset(self) -> None:
        entry = Entry(digest(b"data"), 4)
        for asset, pattern in (
            (None, "not on the release"),
            (Asset(4, "starter", None), "unfinished"),
            (Asset(5, "uploaded", None), "differs"),
        ):
            with self.assertRaisesRegex(BundleError, pattern):
                audio_bundles.verify_asset("a.zip", asset, entry, "")
        with patch.object(audio_bundles, "download") as download:
            audio_bundles.verify_asset("a.zip", Asset(4, "uploaded", None), entry, "base/")
        download.assert_called_once_with("base/a.zip", entry)


class GitHubReleaseTest(unittest.TestCase):
    def release(self, *answers: tuple[int, str]) -> GitHubRelease:
        self.calls: list[list[str]] = []
        remaining = list(answers)

        def run(arguments: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
            self.calls.append(arguments)
            code, output = remaining.pop(0)
            return subprocess.CompletedProcess(arguments, code, output, output)

        return GitHubRelease(run=run)

    def test_assets_are_read_page_by_page(self) -> None:
        def page(start: int, count: int) -> tuple[int, str]:
            items = [
                {"name": str(i), "size": 1, "state": "uploaded"}
                for i in range(start, start + count)
            ]
            return 0, json.dumps(items)

        found = self.release(
            (0, '{"id": 7, "prerelease": true}'), page(0, 100), page(100, 2)
        ).assets()
        assert found is not None
        self.assertEqual(102, len(found))
        self.assertIn("releases/7/assets?per_page=100&page=2", self.calls[-1][-1])

    def test_missing_release_and_errors(self) -> None:
        self.assertIsNone(self.release((1, "gh: Not Found (HTTP 404)")).assets())
        for answers, pattern in (
            ([(1, "HTTP 500")], "could not read"),
            ([(0, '{"id": 7, "prerelease": false}')], "pre-release"),
            ([(0, '{"id": 7, "prerelease": true}'), (1, "no")], "could not list"),
        ):
            with self.assertRaisesRegex(BundleError, pattern):
                self.release(*answers).assets()
        with self.assertRaisesRegex(BundleError, "could not create"):
            self.release((1, "no")).create()
        with self.assertRaisesRegex(BundleError, "could not upload"):
            self.release((1, "no")).upload(Path("a.zip"))

    def test_creates_a_prerelease_and_never_clobbers(self) -> None:
        release = self.release((0, ""), (0, ""))
        release.create()
        release.upload(Path("a.zip"))
        create, upload = self.calls
        self.assertEqual(["gh", "release", "create", "recordings"], create[:4])
        self.assertIn("--prerelease", create)
        self.assertNotIn("--clobber", upload)
        self.assertEqual("hershalpandya/WorksheetPlay", upload[-1])


class MainTest(BundleTestCase):
    def run_main(self, *arguments: str) -> tuple[int, str]:
        errors = io.StringIO()
        registry = patch.object(audio_bundles, "registry")
        unnamed = patch.dict(os.environ, {"APPFORKIDS_APP": ""})
        with unnamed, registry as found, redirect_stderr(errors):
            found.return_value.app.return_value = self.app
            found.return_value.built_apps.return_value = [self.app]
            return audio_bundles.main(list(arguments)), errors.getvalue()

    def test_commands(self) -> None:
        code, errors = self.run_main("check")
        self.assertEqual(1, code)
        self.assertIn("push --app petits-pas", errors)
        with self.server() as server:
            release = FakeRelease(server)
            with (
                patch.object(audio_bundles, "GitHubRelease", return_value=release),
                patch.object(audio_bundles, "download_base", return_value=server.base),
                patch.dict(os.environ, {"APPFORKIDS_RECORDINGS_DIR": str(self.cache)}),
            ):
                for name in ("push", "pull", "check", "count"):
                    self.assertEqual((0, ""), self.run_main(name), name)
                self.assertEqual((0, ""), self.run_main("check", "--app", "petits-pas"))

    def test_defaults(self) -> None:
        with patch.dict(os.environ, {"APPFORKIDS_RECORDINGS_DIR": ""}):
            self.assertEqual(
                Path.home() / ".cache/appforkids/recordings", audio_bundles.cache_folder()
            )
        with patch.dict(os.environ, {"APPFORKIDS_RECORDINGS_REPOSITORY": "a/b"}):
            self.assertEqual(
                "https://github.com/a/b/releases/download/recordings/",
                audio_bundles.download_base("recordings"),
            )


if __name__ == "__main__":
    unittest.main()
