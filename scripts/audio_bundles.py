#!/usr/bin/env python3
"""Keep an app's recordings in GitHub Releases: one bundle per game and one for shared sounds.

Git holds the manifest of approved clips (assets/audio/manifest.json) and a lock file,
app/src/<flavor>/audio-bundles.json, naming each bundle with its SHA-256 and size. The MP3s live in
assets/audio/ on each computer, ignored by git. See docs/adr/0017.

  pull    download the bundles this computer lacks and unpack them into assets/audio/
  push    pack the clips, upload the bundles the release lacks and update the lock file
  check   without a network: the clips on disk are exactly those of the manifest and the lock
  count   with `gh`: how many files the release holds, warning when it is nearly full

pull and check take every app that someone uses, unless --app or APPFORKIDS_APP names one. An
app without recordings needs no lock file.

Bundles are downloaded once per computer, into $APPFORKIDS_RECORDINGS_DIR (default
~/.cache/appforkids/recordings). Downloading needs no token; push uploads with `gh`.
"""

import argparse
import contextlib
import hashlib
import http.client
import io
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from app_registry import AppProfile, default_app_id, registry
from jsonio import DataError, encoded, read_json

REPOSITORY = "hershalpandya/WorksheetPlay"
# Versioned releases and release notes look only at v* tags and full releases.
TAG = "recordings"
LOCK_NAME = "audio-bundles.json"
SHARED = "shared"

# GitHub's limit of files in one release.
RELEASE_LIMIT = 1000
RELEASE_WARNING = 900
# The largest game is about 7 MB; this only stops a wrong lock file from filling memory or the disk.
BUNDLE_LIMIT = 100 * 1024 * 1024

ID = r"[a-z0-9]+(?:-[a-z0-9]+)*"
CLIP_FILE = re.compile(ID + r"\.mp3")
RELEASE_TAG = re.compile(r"(?!v)" + ID)
SHA256 = re.compile(r"[0-9a-f]{64}")

DOWNLOAD_ATTEMPTS = 3
RETRY_SECONDS = 2.0
TIMEOUT_SECONDS = 60
# A part file this old belongs to a download that was killed, not to one still running.
ABANDONED_SECONDS = 24 * 60 * 60


class BundleError(Exception):
    pass


Runner = Callable[..., "subprocess.CompletedProcess[str]"]


def command(name: str, app: AppProfile) -> str:
    python = "python" if sys.platform == "win32" else "python3"
    return f"{python} scripts/audio_bundles.py {name} --app {app.id}"


def cache_folder() -> Path:
    """The one download folder all worktrees of this computer share."""
    override = os.environ.get("APPFORKIDS_RECORDINGS_DIR")
    return Path(override) if override else Path.home() / ".cache/appforkids/recordings"


def repository() -> str:
    return os.environ.get("APPFORKIDS_RECORDINGS_REPOSITORY") or REPOSITORY


def download_base(tag: str) -> str:
    return f"https://github.com/{repository()}/releases/download/{tag}/"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_atomically(path: Path, data: bytes, part_folder: Path | None = None) -> None:
    """Write through a part file, so another process sees the old file or the whole new one."""
    folder = part_folder or path.parent
    handle, name = tempfile.mkstemp(dir=folder, prefix=".recording-", suffix=".part")
    part = Path(name)
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
        part.chmod(0o644)
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)


# The bundle rule


def game_ids(app: AppProfile) -> list[str]:
    """Every game whose clips the app may need, archived revisions included, longest first."""
    paths = [p for p in (app.assets / "games").glob("*.json") if p.name != "catalogue.json"]
    paths += (app.assets / "game-archives").glob("*@*.json")
    ids = set()
    for path in paths:
        game = read_json(path)
        game_id = game.get("id") if isinstance(game, dict) else None
        if not isinstance(game_id, str) or not re.fullmatch(ID, game_id) or game_id == SHARED:
            raise BundleError(f"{path}: invalid game id {game_id!r}")
        ids.add(game_id)
    return sorted(ids, key=lambda game_id: (-len(game_id), game_id))


def bundle_of(clip: str, ids: Iterable[str]) -> str:
    """The game a « game-<id>-… » clip belongs to (ids longest first), else the shared bundle."""
    return next((game for game in ids if clip.startswith(f"game-{game}-")), SHARED)


# Deterministic zips


def zip_bytes(members: Mapping[str, bytes]) -> bytes:
    """A stored zip whose bytes depend only on the names and contents.

    Written here rather than with zipfile, whose headers may change between Python versions.
    """
    files, directory = io.BytesIO(), io.BytesIO()
    version, unix, date = 20, 3 << 8, 1 << 5 | 1  # 1 January 1980, 00:00
    for name in sorted(members):
        data, raw = members[name], name.encode("ascii")
        common = (version, 0, 0, 0, date, zlib.crc32(data), len(data), len(data), len(raw), 0)
        offset = files.tell()
        files.write(struct.pack("<4s5H3I2H", b"PK\x03\x04", *common) + raw + data)
        directory.write(struct.pack("<4sH", b"PK\x01\x02", unix | version))
        directory.write(struct.pack("<5H3I2H", *common))
        directory.write(struct.pack("<3H2I", 0, 0, 0, 0o100644 << 16, offset) + raw)
    count, start, size = len(members), files.tell(), len(directory.getvalue())
    end = struct.pack("<4s4H2IH", b"PK\x05\x06", 0, 0, count, count, size, start, 0)
    return files.getvalue() + directory.getvalue() + end


def unzip(name: str, data: bytes) -> dict[str, bytes]:
    """A bundle's clips by key. Only plain, stored « key.mp3 » members are accepted."""
    members: dict[str, bytes] = {}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            for info in infos:
                if not CLIP_FILE.fullmatch(info.orig_filename):
                    raise BundleError(f"{name}: unsafe member name {info.orig_filename!r}")
                stored = info.compress_type == zipfile.ZIP_STORED
                if not stored or info.file_size != info.compress_size:
                    raise BundleError(f"{name}: {info.filename} is compressed")
            if sum(info.file_size for info in infos) > len(data):
                raise BundleError(f"{name}: members are larger than the bundle")
            for info in infos:
                key = info.filename.removesuffix(".mp3")
                if key in members:
                    raise BundleError(f"{name}: {info.filename} is there twice")
                members[key] = archive.read(info)
    except zipfile.BadZipFile as error:
        raise BundleError(f"{name}: not a readable zip: {error}") from error
    return members


# The manifest, the clips on disk and the lock


def audio_folder(app: AppProfile) -> Path:
    return app.assets / "audio"


def approved_clips(app: AppProfile) -> dict[str, str]:
    """Each manifest clip's key and the SHA-256 of its approved recording."""
    path = audio_folder(app) / "manifest.json"
    manifest = read_json(path)
    clips = manifest.get("clips") if isinstance(manifest, dict) else None
    if not isinstance(clips, dict):
        raise BundleError(f"{path}: expected clips")
    approved = {}
    for key, clip in clips.items():
        approval = clip.get("approval") if isinstance(clip, dict) else None
        digest = approval.get("sha256") if isinstance(approval, dict) else None
        if not re.fullmatch(ID, key) or not isinstance(digest, str):
            raise BundleError(f"{path}: {key!r}: expected a clip with an approved sha256")
        approved[key] = digest
    return approved


def files_on_disk(app: AppProfile) -> dict[str, Path]:
    return {path.stem: path for path in audio_folder(app).glob("*.mp3")}


@dataclass(frozen=True)
class Entry:
    sha256: str
    size: int


@dataclass(frozen=True)
class Lock:
    release: str
    bundles: dict[str, Entry]


def lock_path(app: AppProfile) -> Path:
    return app.folder / LOCK_NAME


def file_name(app: AppProfile, bundle: str, digest: str) -> str:
    return f"{app.id}--{bundle}--{digest[:16]}.zip"


def read_lock(app: AppProfile) -> Lock:
    path = lock_path(app)
    if not path.is_file():
        raise BundleError(f"{path} is missing. Run: {command('push', app)}")
    return parse_lock(app, read_json(path), path)


def parse_lock(app: AppProfile, data: object, path: Path) -> Lock:
    if not isinstance(data, dict) or set(data) != {"release", "bundles"}:
        raise BundleError(f"{path}: expected release and bundles")
    tag, listed = data["release"], data["bundles"]
    if not isinstance(tag, str) or not RELEASE_TAG.fullmatch(tag) or not isinstance(listed, dict):
        raise BundleError(f"{path}: invalid release or bundles")
    bundles: dict[str, Entry] = {}
    games: set[str] = set()
    for name, value in listed.items():
        match = re.fullmatch(rf"{app.id}--({ID})--([0-9a-f]{{16}})\.zip", name)
        digest = value.get("sha256") if isinstance(value, dict) else None
        size = value.get("size") if isinstance(value, dict) else None
        if (
            not match
            or not isinstance(digest, str)
            or not SHA256.fullmatch(digest)
            or not digest.startswith(match[2])
            or type(size) is not int
            or not 0 < size <= BUNDLE_LIMIT
            or match[1] in games
        ):
            raise BundleError(f"{path}: invalid bundle {name!r}")
        games.add(match[1])
        bundles[name] = Entry(digest, size)
    return Lock(tag, bundles)


def write_lock(app: AppProfile, lock: Lock) -> None:
    bundles = {
        name: {"sha256": entry.sha256, "size": entry.size} for name, entry in lock.bundles.items()
    }
    write_atomically(lock_path(app), encoded({"release": lock.release, "bundles": bundles}))


def listed_keys(keys: Iterable[str]) -> str:
    ordered = sorted(keys)
    shown = ", ".join(ordered[:5])
    return f"{len(ordered)} ({shown}{', …' if len(ordered) > 5 else ''})"


def pack(app: AppProfile) -> dict[str, bytes]:
    """The app's bundles by file name, from clips that are exactly the manifest's."""
    approved, present = approved_clips(app), files_on_disk(app)
    missing = approved.keys() - present.keys()
    extra = present.keys() - approved.keys()
    contents = {key: present[key].read_bytes() for key in approved.keys() & present.keys()}
    changed = {key for key, data in contents.items() if sha256(data) != approved[key]}
    problems = [
        f"{what}: {listed_keys(keys)}"
        for what, keys in (("missing", missing), ("changed", changed), ("not approved", extra))
        if keys
    ]
    if problems:
        raise BundleError(
            f"The clips in {audio_folder(app)} are not those of its manifest.\n  "
            + "\n  ".join(problems)
            + f"\nRun: {command('pull', app)}"
        )
    ids = game_ids(app)
    groups: dict[str, dict[str, bytes]] = {}
    for key, data in contents.items():
        groups.setdefault(bundle_of(key, ids), {})[f"{key}.mp3"] = data
    packed = {}
    for bundle, members in sorted(groups.items()):
        data = zip_bytes(members)
        packed[file_name(app, bundle, sha256(data))] = data
    return packed


def entries(packed: Mapping[str, bytes]) -> dict[str, Entry]:
    return {name: Entry(sha256(data), len(data)) for name, data in packed.items()}


def has_no_recordings(app: AppProfile) -> bool:
    """Whether there is nothing to lock: no lock file, no manifest clip and no MP3."""
    return not lock_path(app).is_file() and not approved_clips(app) and not files_on_disk(app)


def check(app: AppProfile, *, unpushed_ok: bool = False) -> int:
    """Raise unless the clips match the manifest and the lock; return how many there are.

    With unpushed_ok the lock must exist but may be behind: a build may use recordings that are
    not uploaded yet.
    """
    if has_no_recordings(app):
        return 0
    lock = read_lock(app)
    packed = pack(app)
    current = entries(packed)
    if current != lock.bundles and not unpushed_ok:
        differing = {name.split("--")[1] for name, _ in current.items() ^ lock.bundles.items()}
        raise BundleError(
            f"{lock_path(app)} is out of date for: {listed_keys(differing)}."
            f"\nRun: {command('push', app)}"
        )
    return len(approved_clips(app))


# Downloading


def read_verified(path: Path, entry: Entry) -> bytes | None:
    """The file's bytes if it is exactly the locked bundle."""
    try:
        if path.stat().st_size != entry.size:
            return None
        data = path.read_bytes()
    except FileNotFoundError:
        return None
    return data if sha256(data) == entry.sha256 else None


def download(url: str, entry: Entry) -> bytes:
    """Fetch a public file, without a token, and accept only the locked bytes."""
    problem = ""
    for attempt in range(DOWNLOAD_ATTEMPTS):
        if attempt:
            time.sleep(RETRY_SECONDS * attempt)
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
                # One byte more than expected, to notice a longer file without reading all of it.
                data = bytes(response.read(entry.size + 1))
        except urllib.error.HTTPError as error:
            error.close()
            problem = f"HTTP {error.code}"
            if error.code < 500 and error.code != 429:
                break
            continue
        except (OSError, http.client.HTTPException) as error:
            problem = str(error)
            continue
        if len(data) != entry.size:
            problem = f"got {len(data)} bytes instead of {entry.size}"
        elif sha256(data) != entry.sha256:
            problem = "the content does not match its SHA-256"
        else:
            return data
    raise BundleError(f"Could not download {url}: {problem}")


def fetch(name: str, entry: Entry, base: str, cache: Path) -> tuple[bytes, bool]:
    """A verified bundle from the shared folder, downloading it first if needed."""
    path = cache / name
    data = read_verified(path, entry)
    if data is not None:
        return data, False
    data = download(base + name, entry)
    try:
        write_atomically(path, data)
    except PermissionError:
        # Windows refuses to replace a file another process is reading; its copy is as good.
        if read_verified(path, entry) is None:
            raise
    return data, True


def remove_abandoned_parts(folder: Path) -> None:
    for part in folder.glob(".recording-*.part"):
        with contextlib.suppress(FileNotFoundError):
            if time.time() - part.stat().st_mtime > ABANDONED_SECONDS:
                part.unlink()


def set_aside(path: Path, in_bundles: set[str], app: AppProfile, cache: Path) -> None:
    """Keep a copy of a recording pull is about to lose, unless a locked bundle holds it: it may
    never have been pushed."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return
    if sha256(data) in in_bundles:
        return
    folder = cache / "replaced" / app.id
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder / f"{path.stem}--{sha256(data)[:16]}.mp3"
    write_atomically(copy, data)
    print(f"Set aside {path.name}: {copy}")


def committed_bundles(app: AppProfile) -> dict[str, Entry]:
    """The bundles of the lock in HEAD and, during a merge, in MERGE_HEAD.

    Resolving a conflict in the lock keeps one side's entries, and the other side's recordings,
    already published, are still listed there.
    """
    bundles: dict[str, Entry] = {}
    for revision in ("HEAD", "MERGE_HEAD"):
        shown = subprocess.run(
            ["git", "-C", str(app.folder), "show", f"{revision}:./{LOCK_NAME}"],
            capture_output=True,
            check=False,
        )
        if shown.returncode == 0:
            with contextlib.suppress(BundleError, ValueError):
                lock = parse_lock(app, json.loads(shown.stdout), lock_path(app))
                bundles.update(lock.bundles)
    return bundles


def fetch_clips(
    bundles: Mapping[str, Entry], base: str, cache: Path
) -> tuple[dict[str, bytes], int]:
    """The clips of these bundles by key, and how many bundles had to be downloaded."""
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda item: fetch(item[0], item[1], base, cache), bundles.items()))
    clips: dict[str, bytes] = {}
    for name, (data, _) in zip(bundles, results, strict=True):
        clips.update(unzip(name, data))
    return clips, sum(new for _, new in results)


def pull(app: AppProfile, cache: Path | None = None, base: str | None = None) -> None:
    """Download what is missing, make assets/audio/ match the manifest, then check it."""
    if has_no_recordings(app):
        print(f"{app.id} has no recordings")
        return
    lock = read_lock(app)
    cache = cache or cache_folder()
    cache.mkdir(parents=True, exist_ok=True)
    remove_abandoned_parts(cache)
    base = base or download_base(lock.release)
    try:
        bundled, downloaded = fetch_clips(lock.bundles, base, cache)
    except BundleError as error:
        raise BundleError(
            f"{error}\nIf the release lacks it, run on a computer with the clips:"
            f" {command('push', app)}"
        ) from error
    print(f"Downloaded {downloaded} of {len(lock.bundles)} bundles into {cache}")

    audio = audio_folder(app)
    remove_abandoned_parts(app.folder)
    approved, present = approved_clips(app), files_on_disk(app)
    locked = {sha256(data) for data in bundled.values()}
    in_bundles = set(locked)
    lacking = {
        key: digest
        for key, digest in approved.items()
        if not (key in present and sha256(present[key].read_bytes()) == digest)
        and not (key in bundled and sha256(bundled[key]) == digest)
    }
    if lacking:
        others = {n: e for n, e in committed_bundles(app).items() if n not in lock.bundles}
        for key, data in fetch_clips(others, base, cache)[0].items():
            in_bundles.add(sha256(data))
            if lacking.get(key) == sha256(data):
                bundled[key] = data
    written = removed = 0
    lost = []
    for key, digest in approved.items():
        path = present.get(key)
        if path and sha256(path.read_bytes()) == digest:
            continue
        recorded = bundled.get(key)
        if recorded is None or sha256(recorded) != digest:
            lost.append(key)
            continue
        if path:
            set_aside(path, in_bundles, app, cache)
        # The part file is outside assets/, so an interrupted pull leaves nothing Gradle packages.
        write_atomically(audio / f"{key}.mp3", recorded, part_folder=app.folder)
        written += 1
    for key in sorted(present.keys() - approved.keys()):
        set_aside(present[key], in_bundles, app, cache)
        present[key].unlink(missing_ok=True)
        removed += 1
    print(f"Unpacked {written} clips and removed {removed} stale ones in {audio}")
    if lost:
        raise BundleError(
            f"No locked bundle holds the approved recording of {listed_keys(lost)}."
            f"\nRun on the computer that recorded them: {command('push', app)}"
        )
    # A clip the lock does not list came from this computer or, after a merge, from the other
    # side's lock: the clips are complete and push brings the lock up to date.
    unlisted = [key for key, digest in approved.items() if digest not in locked]
    if unlisted:
        print(
            f"The clips are complete, but {lock_path(app).name} does not list"
            f" {listed_keys(unlisted)}.\nRun: {command('push', app)}"
        )
        return
    check(app)
    print(f"All {len(approved)} clips of {app.id} match the manifest and the lock")


# Uploading


@dataclass(frozen=True)
class Asset:
    size: int
    state: str
    digest: str | None


class GitHubRelease:
    """The recordings release, through `gh`. It only ever adds files."""

    def __init__(self, tag: str = TAG, run: Runner = subprocess.run) -> None:
        self.tag = tag
        self.repository = repository()
        self.base = download_base(tag)
        self.run = run

    def gh(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return self.run(["gh", *arguments], capture_output=True, text=True, check=False)

    def assets(self) -> dict[str, Asset] | None:
        """The release's files by name, or None if there is no release yet."""
        result = self.gh("api", f"repos/{self.repository}/releases/tags/{self.tag}")
        if result.returncode != 0:
            if "HTTP 404" in result.stderr:
                return None
            raise BundleError(f"gh could not read release {self.tag}: {result.stderr.strip()}")
        release = json.loads(result.stdout)
        if not release["prerelease"]:
            raise BundleError(f"Release {self.tag} must be marked as a pre-release")
        assets: dict[str, Asset] = {}
        page = 1
        while True:
            endpoint = f"repos/{self.repository}/releases/{int(release['id'])}/assets"
            result = self.gh("api", f"{endpoint}?per_page=100&page={page}")
            if result.returncode != 0:
                raise BundleError(f"gh could not list the release: {result.stderr.strip()}")
            batch = json.loads(result.stdout)
            for item in batch:
                assets[item["name"]] = Asset(item["size"], item["state"], item.get("digest"))
            if len(batch) < 100:
                return assets
            page += 1

    def create(self) -> None:
        result = self.gh(
            "release",
            "create",
            self.tag,
            "--repo",
            self.repository,
            "--prerelease",
            "--latest=false",
            "--title",
            "Recordings",
            "--notes",
            "Read-aloud recordings used to build the apps. Files here are never replaced or "
            "deleted, so older commits still build.",
        )
        if result.returncode != 0:
            raise BundleError(f"gh could not create release {self.tag}: {result.stderr.strip()}")

    def upload(self, path: Path) -> None:
        # Never --clobber: a published bundle is not overwritten.
        result = self.gh("release", "upload", self.tag, str(path), "--repo", self.repository)
        if result.returncode != 0:
            raise BundleError(f"gh could not upload {path.name}: {result.stderr.strip()}")


def verify_asset(name: str, asset: Asset | None, entry: Entry, base: str) -> None:
    """Raise unless the release holds exactly these bytes under this name."""
    if asset is None:
        raise BundleError(f"{name} is not on the release after uploading it")
    if asset.state != "uploaded":
        raise BundleError(
            f"{name} is on the release in state {asset.state!r}: another push is running, or an"
            " upload failed. In the second case delete that unfinished file on GitHub and retry."
        )
    if asset.size != entry.size or asset.digest not in (None, f"sha256:{entry.sha256}"):
        raise BundleError(f"{name} on the release differs from the packed bundle")
    if asset.digest is None:
        download(base + name, entry)


def warn_if_nearly_full(tag: str, files: int) -> None:
    if files < RELEASE_WARNING:
        return
    # GitHub Actions shows such a line on the run's summary.
    prefix = "::warning::" if os.environ.get("GITHUB_ACTIONS") else "WARNING: "
    print(
        f"{prefix}Release {tag} holds {files} of {RELEASE_LIMIT} files;"
        " a second release will be needed (docs/adr/0017).",
        file=sys.stderr,
    )


def count(release: GitHubRelease) -> None:
    assets = release.assets()
    if assets is None:
        raise BundleError(f"There is no release {release.tag}")
    print(f"Release {release.tag} holds {len(assets)} of {RELEASE_LIMIT} files")
    warn_if_nearly_full(release.tag, len(assets))


def push(app: AppProfile, release: GitHubRelease, cache: Path | None = None) -> None:
    """Upload the bundles the release lacks, verify them, and only then update the lock."""
    if has_no_recordings(app):
        print(f"{app.id} has no recordings")
        return
    packed = pack(app)
    wanted = entries(packed)
    assets = release.assets()
    if assets is None:
        release.create()
        assets = {}
        print(f"Created the pre-release {release.tag}")
    missing = [name for name in packed if name not in assets]
    total = len(assets) + len(missing)
    if total > RELEASE_LIMIT:
        raise BundleError(
            f"Release {release.tag} would hold {total} files; the limit is {RELEASE_LIMIT}."
            " Add a second release (docs/adr/0017)."
        )
    warn_if_nearly_full(release.tag, total)
    cache = cache or cache_folder()
    cache.mkdir(parents=True, exist_ok=True)
    for name in missing:
        path = cache / name
        if read_verified(path, wanted[name]) is None:
            write_atomically(path, packed[name])
        print(f"Uploading {name} ({wanted[name].size} bytes)", flush=True)
        try:
            release.upload(path)
        except BundleError:
            # Another session may have uploaded the same bundle meanwhile; verified below.
            if name not in (release.assets() or {}):
                raise
    uploaded = release.assets() or {}
    for name, entry in wanted.items():
        verify_asset(name, uploaded.get(name), entry, release.base)
    lock = Lock(release.tag, wanted)
    if lock_path(app).is_file() and read_lock(app) == lock:
        print(f"Uploaded {len(missing)} bundles; {lock_path(app).name} already matches")
        return
    write_lock(app, lock)
    print(f"Uploaded {len(missing)} bundles; commit {lock_path(app)} with the manifest")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=("pull", "push", "check", "count"))
    parser.add_argument("--app", help="registered app ID")
    parser.add_argument(
        "--unpushed-ok",
        action="store_true",
        help="check: accept recordings the lock does not list yet, as builds do",
    )
    options = parser.parse_args(arguments)
    try:
        if options.command == "count":
            count(GitHubRelease())
            return 0
        named = options.app or os.environ.get("APPFORKIDS_APP")
        if options.command == "push":
            push(registry().app(named or default_app_id()), GitHubRelease())
            return 0
        # A testOnly app never has recordings to publish or audit.
        every = [app for app in registry().user_apps() if app.folder.is_dir()]
        for app in [registry().app(named)] if named else every:
            if options.command == "pull":
                pull(app)
            else:
                clips = check(app, unpushed_ok=options.unpushed_ok)
                print(f"{app.id}: {clips} recordings match")
    except (BundleError, DataError, OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
