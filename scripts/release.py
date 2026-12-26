#!/usr/bin/env python3
"""Validate and approve a reviewed game revision and build a signed family APK."""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app_registry import AppProfile, app_of, default_app_id, registry
from audio_bundles import BundleError
from game_format import GAME_ID, AppVocabulary, classification_labels, validate_game
from jsonio import DataError, encoded, fields, nonempty, read_json, text_array, unique_fields
from play_packs import PackError
from play_packs import check as check_play_bundle
from release_snapshot import (
    ART,
    fingerprint,
    opened,
    stage_media,
    verified_approval,
    verify_preview_apk,
)

REPO = Path(__file__).resolve().parents[1]

# Any failure of the release tools, including a game or JSON file they refuse.
ReleaseError = DataError

__all__ = ["ReleaseError", "encoded", "read_json", "unique_fields", "validate_game"]


@dataclass(frozen=True)
class ReleaseContext:
    """Where an app's bundled starters and their approvals live, and the app's vocabulary."""

    starter: Path
    approvals: Path
    vocabulary: AppVocabulary

    @property
    def app(self) -> AppProfile:
        return self.vocabulary.app


def context_for(app_id: str, starter: Path | None = None) -> ReleaseContext:
    vocabulary = AppVocabulary.for_app(app_id)
    app = vocabulary.app
    approvals = app.folder / "starter-approvals.json"
    if starter is not None:
        approvals = starter / "approvals.json"
    return ReleaseContext(starter or app.assets / "games", approvals, vocabulary)


SELECTOR = re.compile(rf"({GAME_ID})@([1-9][0-9]*)")


def starter_games(context: ReleaseContext) -> dict[str, dict[str, Any]]:
    catalogue = context.starter / "catalogue.json"
    data = read_json(catalogue)
    fields(data, {"games"}, set(), catalogue)
    if not isinstance(data["games"], list) or not data["games"]:
        raise ReleaseError(f"{catalogue}: games must list at least one game definition")

    games = {}
    approvals = read_json(context.approvals)
    if not isinstance(approvals, dict):
        raise ReleaseError(f"{context.approvals}: expected game IDs and their approval hashes")
    for name in data["games"]:
        if (
            not isinstance(name, str)
            or name == catalogue.name
            or not re.fullmatch(rf"{GAME_ID}\.json", name)
        ):
            raise ReleaseError(f"{catalogue}: invalid game asset name {name!r}")
        path = context.starter / name
        if not path.is_file():
            raise ReleaseError(f"{catalogue}: missing game asset {path}")
        game = validate_game(read_json(path), path, context.vocabulary)
        if game["id"] in games:
            raise ReleaseError(f"{catalogue}: duplicate game ID {game['id']!r}")
        if approvals.get(game["id"]) != receipt(game)["sha256"]:
            raise ReleaseError(
                f"{path}: restore the approved starter; approve changes as a separate revision"
            )
        games[game["id"]] = game
    for game_id in sorted(approvals.keys() - games.keys()):
        raise ReleaseError(f"{catalogue}: missing game asset for approved starter {game_id!r}")
    return games


def receipt(game: dict[str, Any]) -> dict[str, Any]:
    return {"sha256": hashlib.sha256(encoded(game)).hexdigest(), "game": game}


def publish_receipt(store: Path, identifier: str, approval: dict[str, Any]) -> None:
    store.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = store / f"{identifier}.json"
    with tempfile.TemporaryDirectory(dir=store) as directory:
        temporary = Path(directory) / "approval.json"
        temporary.write_bytes(encoded(approval))
        try:
            os.link(temporary, target)
        except FileExistsError:
            if read_json(target) != approval:
                raise ReleaseError(
                    f"{identifier} already has an approval; increase the revision"
                ) from None


def approve_opened(
    store: Path, preview: Path, fingerprint: str | None, context: ReleaseContext
) -> None:
    from worksheet_drafts import private

    store = private(store)
    record = read_json(private(preview))
    if not isinstance(record, dict) or set(record) != {"openedPreview"}:
        raise ReleaseError("Open a frozen preview before recording its approval")
    snapshot = record["openedPreview"]
    payload = opened(snapshot, context.vocabulary)
    if fingerprint is None or fingerprint != snapshot["sha256"]:
        raise ReleaseError("Supply the exact fingerprint printed when the preview opened")
    game = payload["game"]
    starter = starter_games(context).get(game["id"])
    if (
        starter
        and game["revision"] <= starter["revision"]
        and game != {**starter, "app": context.app.id}
    ):
        raise ReleaseError("Increase the revision beyond the bundled starter revision")
    identifier = f"{game['id']}@{game['revision']}"
    publish_receipt(store / context.app.id, identifier, snapshot)
    print(f"Approved {context.app.id} {identifier} {fingerprint} — {payload['classification']}")


def release_games(
    store: Path | None,
    identifiers: list[str],
    context: ReleaseContext,
    snapshots: list[dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    games = starter_games(context)
    selected = set()
    for identifier in identifiers:
        match = SELECTOR.fullmatch(identifier)
        if not match:
            raise ReleaseError(f"Invalid selection {identifier!r}; use game-id@revision")
        game_id, revision = match.groups()
        if game_id in selected:
            raise ReleaseError(f"Duplicate game ID {game_id!r}; select only one approved revision")
        selected.add(game_id)
        if store is None:
            raise ReleaseError("--store is required when choosing approved games")
        path = store / context.app.id / f"{identifier}.json"
        if not path.is_file() and context.app.legacy_approvals:
            path = store / f"{identifier}.json"
        if not path.is_file():
            raise ReleaseError(f"{identifier} is not approved; missing approval asset {path}")
        data = read_json(path)
        frozen = None
        if isinstance(data, dict) and "snapshot" in data:
            frozen = verified_approval(data, context.vocabulary)
            game = frozen["game"]
        else:
            if not context.app.legacy_approvals:
                raise ReleaseError(f"{path}: legacy approvals are only valid for Petits Pas")
            fields(data, {"sha256", "game"}, set(), path)
            game = validate_game(data["game"], path, context.vocabulary)
            if data != receipt(game) or "app" in game:
                raise ReleaseError(f"{path}: approval does not match its game")
        if game["id"] != game_id or str(game["revision"]) != revision:
            raise ReleaseError(f"{path}: approval does not match its game")
        if frozen is not None:
            if game_id in games and game["revision"] < games[game_id]["revision"]:
                raise ReleaseError(f"{path}: approved revision is older than its bundled starter")
            if snapshots is not None:
                snapshots.append(frozen)
            games[game_id] = game
            continue
        # A saved release selection can still list an approval already shipped in the catalogue.
        if game_id in games and game["revision"] <= games[game_id]["revision"]:
            continue
        games[game_id] = game
    return games


def package_catalogue(
    output: Path,
    selection: Path | None,
    context: ReleaseContext,
    *,
    with_media: bool = False,
) -> None:
    store, identifiers = None, []
    if selection:
        manifest = read_json(selection)
        fields(manifest, {"store", "games"}, {"app"}, selection)
        if app_of(manifest) != context.app.id:
            raise ReleaseError(f"{selection}: release selection belongs to a different app")
        identifiers = manifest["games"]
        text_array(identifiers, f"{selection}: games", 0)
        store_value = manifest["store"]
        if store_value is not None or identifiers:
            nonempty(store_value, f"{selection}: store")
            store = Path(store_value)
    snapshots: list[dict[str, Any]] = []
    games = release_games(store, identifiers, context, snapshots)

    output.mkdir(parents=True, exist_ok=True)
    for version in context.vocabulary.digests:
        vocabulary = context.vocabulary.verified(version)
        shutil.copyfile(vocabulary, output / vocabulary.name)
    series_source = context.app.assets / "series.json"
    if series_source.is_file():
        shutil.copyfile(series_source, output / "series.json")
    assets = output / "games"
    assets.mkdir(parents=True, exist_ok=True)
    filenames = [f"{game_id}.json" for game_id in games]
    for obsolete in assets.glob("*.json"):
        if obsolete.name != "catalogue.json" and obsolete.name not in filenames:
            obsolete.unlink()
    for game_id, game in games.items():
        (assets / f"{game_id}.json").write_bytes(encoded(game))
    (assets / "catalogue.json").write_bytes(encoded({"games": filenames}))
    # Saved places can refer to an older bundled definition. Keep these out of the
    # playable catalogue, but package them alongside it for resuming those rounds.
    archive_source = context.app.assets / "game-archives"
    archive_target = output / "game-archives"
    if archive_target.exists():
        shutil.rmtree(archive_target)
    if archive_source.is_dir():
        shutil.copytree(
            archive_source,
            archive_target,
            ignore=shutil.ignore_patterns("media-sha256.json"),
        )
    if with_media or snapshots:
        stage_media(output, context.app, snapshots)
        if archive_source.is_dir():
            check_archive_media(archive_source, output, context.app)


def check_archive_media(archives: Path, output: Path, app: AppProfile) -> None:
    """Keep the explicit media of archived rounds at its shipped bytes."""
    references: set[str] = set()

    def collect(value: Any) -> None:
        if isinstance(value, dict):
            if "clip" in value:
                references.add(f"audio/{value['clip']}.mp3")
            if "art" in value:
                references.add(f"art/{value['art']}.webp")
            for item in value.values():
                collect(item)
        elif isinstance(value, list):
            for item in value:
                collect(item)

    for path in archives.glob("*@*.json"):
        collect(read_json(path))
    lock = read_json(archives / "media-sha256.json")
    if not isinstance(lock, dict) or set(lock) != references:
        raise ReleaseError(f"{archives}: archived media lock does not match definitions")
    for name, digest in lock.items():
        if not re.fullmatch(r"(?:audio/[a-z0-9-]+\.mp3|art/[a-z0-9-]+/[a-z0-9-]+\.webp)", name):
            raise ReleaseError(f"{archives}: invalid archived media path {name!r}")
        source = ART / name.removeprefix("art/") if name.startswith("art/") else app.assets / name
        for path in (source, output / name):
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ReleaseError(f"{archives}: archived round needs unchanged media {name}")


@dataclass(frozen=True)
class ApkInfo:
    """Identity, version metadata, and signing certificates extracted from an APK."""

    package: str
    version_code: int
    version_name: str
    certificates: list[str]


def validate_version_name(raw: str) -> str:
    """Normalize and validate an Android versionName override."""
    name = raw.strip()
    if not name or len(name) > 64 or any(ord(ch) < 32 for ch in name):
        raise ReleaseError(
            "--version-name must be 1..64 printable characters without control characters"
        )
    return name


def parse_apk_identity(signature_output: str, badging_output: str, apk: Path) -> ApkInfo:
    """Parse signing certs, package ID, versionCode, and versionName from tool outputs."""
    certificates = re.findall(
        r"^Signer #\d+ certificate SHA-256 digest: (\w+)$", signature_output, re.M
    )
    identity = re.search(
        r"^package: name='([^']+)' versionCode='(\d+)' versionName='([^']*)'",
        badging_output,
        re.M,
    )
    if not certificates or not identity:
        raise ReleaseError(f"{apk}: could not read the signed APK identity and version")
    return ApkInfo(identity[1], int(identity[2]), identity[3], certificates)


def inspect_apk_details(apk: Path, sdk_tools: Path) -> ApkInfo:
    """Read package ID, versionCode, versionName, and SHA-256 signing certs from an APK."""
    signature = subprocess.run(
        [
            sdk_tools / ("apksigner.bat" if sys.platform == "win32" else "apksigner"),
            "verify",
            "--print-certs",
            apk,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    manifest = subprocess.run(
        [sdk_tools / ("aapt.exe" if sys.platform == "win32" else "aapt"), "dump", "badging", apk],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return parse_apk_identity(signature, manifest, apk)


def require_signing_key() -> None:
    for key in (
        "APPFORKIDS_KEYSTORE",
        "APPFORKIDS_KEY_ALIAS",
        "APPFORKIDS_STORE_PASSWORD",
        "APPFORKIDS_KEY_PASSWORD",
    ):
        if not os.environ.get(key):
            raise ReleaseError(f"Set {key} to configure release signing; see the README")


def gradle() -> Path:
    return REPO / ("gradlew.bat" if sys.platform == "win32" else "gradlew")


def bundle_certificates(bundle: Path) -> list[str]:
    """The SHA-256 of each certificate that signed an app bundle, which apksigner cannot read."""
    java_home = os.environ.get("JAVA_HOME")
    keytool = Path(java_home) / "bin/keytool" if java_home else Path("keytool")
    output = subprocess.run(
        [keytool, "-J-Duser.language=en", "-printcert", "-jarfile", bundle],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    found = re.findall(r"^\s*SHA256: ([0-9A-F:]+)$", output, re.M)
    return [value.replace(":", "").lower() for value in found]


def build_bundle(app: AppProfile, version_code: int, version_name: str, output: Path) -> None:
    """Build the signed app bundle for Google Play, with one asset pack per game."""
    if not 1 <= version_code <= 2100000000:
        raise ReleaseError("--version-code must be between 1 and 2100000000")
    if output.suffix != ".aab":
        raise ReleaseError("--output must end in .aab")
    require_signing_key()
    with tempfile.TemporaryDirectory(prefix="appforkids-bundle-") as directory:
        build = Path(directory) / "build"
        subprocess.run(
            [
                gradle(),
                f":app:bundle{app.gradle_variant('release')}",
                f"-PappforkidsPlayApp={app.id}",
                f"-PappforkidsReleaseBuildDir={build}",
                f"-PappforkidsVersionCode={version_code}",
                f"-PappforkidsVersionName={validate_version_name(version_name)}",
            ],
            cwd=REPO,
            check=True,
        )
        variant = app.gradle_variant("release")
        folder = build / "outputs/bundle" / (variant[0].lower() + variant[1:])
        bundle = folder / f"app-{app.flavor}-release.aab"
        print(check_play_bundle(app, bundle, version_code))
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bundle, output)
    print(f"Built signed {app.application_id} version {version_code} for Google Play: {output}")


def build_apk(args: argparse.Namespace, context: ReleaseContext) -> None:
    if args.game and args.store is None:
        raise ReleaseError("--store is required when choosing approved games")
    snapshots: list[dict[str, Any]] = []
    release_games(args.store, args.game, context, snapshots)
    if not 1 <= args.version_code <= 2100000000:
        raise ReleaseError("--version-code must be between 1 and 2100000000")
    version_name = (
        validate_version_name(args.version_name) if args.version_name is not None else None
    )
    if args.output.suffix != ".apk":
        raise ReleaseError("--output must end in .apk")

    require_signing_key()
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if not sdk:
        raise ReleaseError("Set ANDROID_HOME to the Android SDK; see the README")
    sdk_tools = Path(sdk) / "build-tools/36.0.0"
    previous_certificates = None
    if args.previous_apk:
        previous = inspect_apk_details(args.previous_apk.resolve(), sdk_tools)
        previous_certificates = previous.certificates
        if (
            previous.package != context.app.application_id
            or args.version_code <= previous.version_code
        ):
            raise ReleaseError(
                f"Use a previous {context.app.application_id} APK and a version code higher than {previous.version_code}"
            )

    with tempfile.TemporaryDirectory(prefix="appforkids-release-") as directory:
        work = Path(directory)
        manifest = work / "selection.json"
        manifest.write_bytes(
            encoded(
                {
                    "app": context.app.id,
                    "store": str(args.store.resolve()) if args.store else None,
                    "games": args.game,
                }
            )
        )
        build = work / "build"
        gradle_command: list[str | Path] = [
            gradle(),
            f":app:assemble{context.app.gradle_variant('release')}",
            f"-PappforkidsReleaseSelection={manifest}",
            f"-PappforkidsReleaseBuildDir={build}",
            f"-PappforkidsVersionCode={args.version_code}",
        ]
        if version_name is not None:
            gradle_command.append(f"-PappforkidsVersionName={version_name}")
        subprocess.run(gradle_command, cwd=REPO, check=True)
        apk = context.app.apk(build, "release")
        info = inspect_apk_details(apk, sdk_tools)
        if (
            info.package != context.app.application_id
            or info.version_code != args.version_code
            or (version_name is not None and info.version_name != version_name)
        ):
            raise ReleaseError(
                f"{apk}: unexpected APK identity {info.package!r}, versionCode {info.version_code}, or versionName {info.version_name!r}"
            )
        if previous_certificates is not None and info.certificates != previous_certificates:
            raise ReleaseError("The update was signed with a different key from the previous APK")
        from zipfile import ZipFile

        with ZipFile(apk) as archive:
            aapt2 = sdk_tools / ("aapt2.exe" if sys.platform == "win32" else "aapt2")
            for payload in snapshots:
                snapshot = {"sha256": fingerprint(payload), "snapshot": payload}
                verify_preview_apk(snapshot, context.vocabulary, apk, aapt2=aapt2)
                game = payload["game"]
                if archive.read(f"assets/games/{game['id']}.json") != encoded(game):
                    raise ReleaseError(f"{apk}: packaged game differs from approved snapshot")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.output.parent) as publication:
            temporary = Path(publication) / "release.apk"
            shutil.copyfile(apk, temporary)
            temporary.replace(args.output)
    print(f"Built signed {context.app.application_id} version {args.version_code}: {args.output}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validation = commands.add_parser("validate", help="check a draft before preview")
    validation.add_argument("--app", default=default_app_id(), help="registered app ID")
    validation.add_argument("draft", type=Path)
    approval = commands.add_parser("approve", help="approve the reviewed draft")
    approval.add_argument("--app", default=default_app_id(), help="registered app ID")
    approval.add_argument("--store", required=True, type=Path)
    approval.add_argument("--fingerprint", help="fingerprint printed when the preview opened")
    approval.add_argument("draft", type=Path, help="opened preview receipt")
    release = commands.add_parser("build", help="build a signed APK from selected approvals")
    release.add_argument("--app", default=default_app_id(), help="registered app ID")
    release.add_argument("--store", type=Path)
    release.add_argument("--game", action="append", default=[], metavar="ID@REVISION")
    release.add_argument("--version-code", required=True, type=int)
    release.add_argument("--version-name", help="Android versionName (defaults to <versionCode>.0)")
    release.add_argument("--output", required=True, type=Path)
    release.add_argument(
        "--previous-apk", type=Path, help="verify an update against this signed APK"
    )
    play = commands.add_parser("bundle", help="build the signed app bundle for Google Play")
    play.add_argument("--app", default=default_app_id(), help="registered app ID")
    play.add_argument("--version-code", required=True, type=int)
    play.add_argument("--version-name", required=True, help="Android versionName")
    play.add_argument("--output", required=True, type=Path)
    package = commands.add_parser("package-catalogue", help="stage the game assets for Gradle")
    package.add_argument("output", type=Path)
    package.add_argument("--selection", type=Path)
    package.add_argument("--with-media", action="store_true")
    package.add_argument("--app", default=default_app_id(), help="registered app ID")
    args = parser.parse_args()
    try:
        starter = (
            REPO / "tests/fixtures/starter-catalogue"
            if os.environ.get("APPFORKIDS_TEST_STARTERS") == "1"
            else None
        )
        app = registry().app(args.app)
        context = context_for(app.id, starter if app.legacy_approvals else None)

        if args.command == "validate":
            game = validate_game(read_json(args.draft), args.draft, context.vocabulary)
            print(
                f"Validated {game['id']}@{game['revision']} — {classification_labels(game, args.draft, context.vocabulary)}"
            )
        elif args.command == "approve":
            approve_opened(args.store, args.draft, args.fingerprint, context)
        elif args.command == "build":
            build_apk(args, context)
        elif args.command == "bundle":
            build_bundle(app, args.version_code, args.version_name, args.output)
        else:
            package_catalogue(args.output, args.selection, context, with_media=args.with_media)
    except (
        OSError,
        ValueError,
        ReleaseError,
        PackError,
        BundleError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"Release stopped: {error}", file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.modules["release"] = sys.modules[__name__]
    sys.exit(main())
