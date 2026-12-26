#!/usr/bin/env python3
"""Build every published app with the family key and publish the APKs as GitHub Releases.

A build of main replaces the files of one rolling pre-release tagged `latest`. A build of a
`vMAJOR.MINOR.PATCH` tag on `main` gets its own release marked Latest, which is kept. CI runs
both; see docs/release-policy.md and docs/adr/0010-publish-signed-apks.md. `build-play` makes the
app bundle for Google Play, which the maintainer uploads.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app_registry import REPO, AppProfile, load_registry
from jsonio import read_json
from play_packs import CONFIG as PLAY_CONFIG
from release import ReleaseError, bundle_certificates, inspect_apk_details

CERTIFICATE = REPO / "config/release-certificate.sha256"
# Google signs what families install from Google Play; ours only signs the upload (docs/adr/0016).
UPLOAD_CERTIFICATE = REPO / "config/upload-certificate.sha256"
ROLLING = "latest"
SEMVER_TAG = re.compile(r"^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
LEGACY_TAG = re.compile(r"^v([1-9][0-9]*)$")
COMMIT_SHA = re.compile(r"^[0-9a-fA-F]{7,40}$")


class PublishError(Exception):
    pass


# The part of subprocess.run that this script uses; tests pass a recording fake.
Runner = Callable[..., subprocess.CompletedProcess[str]]


def gh(
    *arguments: str, check: bool = True, run: Runner = subprocess.run
) -> subprocess.CompletedProcess[str]:
    return run(["gh", *arguments], check=check, capture_output=True, text=True)


def family_certificate() -> str:
    return CERTIFICATE.read_text(encoding="ascii").strip()


def require_family_signature(apk: Path, certificates: list[str]) -> None:
    if certificates != [family_certificate()]:
        raise PublishError(f"{apk}: not signed with the family key, so it cannot update the tablet")


def require_upload_signature(bundle: Path, certificates: list[str]) -> None:
    if not UPLOAD_CERTIFICATE.is_file():
        raise PublishError(
            f"{UPLOAD_CERTIFICATE} is missing. Run scripts/setup-upload-key.sh once."
        )
    if certificates != [UPLOAD_CERTIFICATE.read_text(encoding="ascii").strip()]:
        raise PublishError(f"{bundle}: not signed with the upload key, so Google Play refuses it")


def built_apps() -> list[AppProfile]:
    """Return the apps to publish: those Gradle builds, except the testOnly ones."""
    return [app for app in load_registry().user_apps() if app.folder.is_dir()]


def parse_semver(tag: str) -> tuple[int, int, int] | None:
    """Return (major, minor, patch) for a strict SemVer vX.Y.Z tag, else None."""
    match = SEMVER_TAG.fullmatch(tag)
    if not match:
        return None
    return int(match[1]), int(match[2]), int(match[3])


def version_name_for_ref(ref: str, sha: str) -> str:
    """Derive Android versionName and validate the publishing git ref and commit SHA."""
    if not COMMIT_SHA.fullmatch(sha):
        raise PublishError(f"{sha!r}: expected a 7..40 hex commit SHA")
    if ref == "refs/heads/main":
        return f"main-{sha[:7].lower()}"
    if ref.startswith("refs/tags/"):
        tag = ref.removeprefix("refs/tags/")
        if parse_semver(tag) is None:
            raise PublishError(f"{ref}: tag must match vMAJOR.MINOR.PATCH (e.g. v1.0.0)")
        return tag.removeprefix("v")
    raise PublishError(f"{ref}: publish only from main or a vMAJOR.MINOR.PATCH tag")


def build(
    output: Path, version_code: int, ref: str, sha: str, run: Runner = subprocess.run
) -> None:
    version_name = version_name_for_ref(ref, sha)
    sdk_tools = Path(os.environ["ANDROID_HOME"]) / "build-tools/36.0.0"
    for app in built_apps():
        apk = output / f"{app.id}.apk"
        run(
            [
                sys.executable,
                REPO / "scripts/release.py",
                "build",
                "--app",
                app.id,
                "--version-code",
                str(version_code),
                "--version-name",
                version_name,
                "--output",
                apk,
            ],
            check=True,
        )
        info = inspect_apk_details(apk, sdk_tools)
        require_family_signature(apk, info.certificates)
        if info.version_name != version_name:
            raise PublishError(
                f"{apk}: expected versionName {version_name!r}, got {info.version_name!r}"
            )


def build_play(
    output: Path, version_code: int, ref: str, sha: str, run: Runner = subprocess.run
) -> None:
    """Build the bundle that the maintainer uploads to Google Play, for each app that has one.

    It is never published on GitHub: families install the APK from there.
    """
    version_name = version_name_for_ref(ref, sha)
    for app in built_apps():
        if not (app.folder / PLAY_CONFIG).is_file():
            continue
        bundle = output / f"{app.id}.aab"
        command = [sys.executable, REPO / "scripts/release.py", "bundle", "--app", app.id]
        command += ["--version-code", str(version_code), "--version-name", version_name]
        run([*command, "--output", bundle], check=True)
        require_upload_signature(bundle, bundle_certificates(bundle))


def check_ref(ref: str, sha: str) -> None:
    """Refuse, before the key is used, anything but main or a vMAJOR.MINOR.PATCH tag on main.

    This catches mistakes. A tagged commit supplies its own workflow, so it is no defence
    against someone who can push tags.
    """
    version_name_for_ref(ref, sha)
    if ref == "refs/heads/main":
        return
    status = gh("api", f"repos/{{owner}}/{{repo}}/compare/main...{sha}", "--jq", ".status")
    if status.stdout.strip() not in ("identical", "behind"):
        raise PublishError(f"{ref}: the tagged commit is not on main")


def select_previous_tag(releases: list[dict[str, Any]], current_tag: str) -> str | None:
    """Pick the previous published versioned tag to diff against for release notes."""
    semver_candidates: list[tuple[tuple[int, int, int], str]] = []
    legacy_candidates: list[tuple[int, str]] = []
    for item in releases:
        if item.get("draft") or item.get("prerelease"):
            continue
        tag = item.get("tag_name")
        if not isinstance(tag, str) or tag in (ROLLING, current_tag):
            continue
        parsed = parse_semver(tag)
        if parsed is not None:
            semver_candidates.append((parsed, tag))
            continue
        legacy = LEGACY_TAG.fullmatch(tag)
        if legacy is not None:
            legacy_candidates.append((int(legacy[1]), tag))

    if semver_candidates:
        current_semver = parse_semver(current_tag)
        if current_semver is not None:
            semver_candidates = [pair for pair in semver_candidates if pair[0] < current_semver]
        if semver_candidates:
            return max(semver_candidates)[1]
    if legacy_candidates:
        return max(legacy_candidates)[1]
    return None


def find_previous_tag(current_tag: str) -> str | None:
    result = gh("api", "--paginate", "repos/{owner}/{repo}/releases", "--jq", ".[]", check=False)
    if result.returncode != 0:
        return None
    releases: list[dict[str, Any]] = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            return None
        if isinstance(parsed, dict):
            releases.append(parsed)
    return select_previous_tag(releases, current_tag)


def tag_annotation(tag: str) -> str:
    """Return the annotated tag message if `tag` is an annotated tag, else an empty string."""
    ref_result = gh("api", f"repos/{{owner}}/{{repo}}/git/ref/tags/{tag}", check=False)
    if ref_result.returncode != 0:
        return ""
    try:
        ref_data = json.loads(ref_result.stdout)
    except json.JSONDecodeError:
        return ""
    obj = ref_data.get("object") if isinstance(ref_data, dict) else None
    if not isinstance(obj, dict) or obj.get("type") != "tag":
        return ""
    sha = obj.get("sha")
    if not isinstance(sha, str) or not sha:
        return ""
    tag_result = gh(
        "api", f"repos/{{owner}}/{{repo}}/git/tags/{sha}", "--jq", ".message", check=False
    )
    return tag_result.stdout.strip() if tag_result.returncode == 0 else ""


def generate_pr_notes(tag: str, sha: str, previous_tag: str | None) -> str:
    """Generate categorized PR notes using GitHub's Release Notes API (.github/release.yml)."""
    args = [
        "api",
        "--method",
        "POST",
        "repos/{owner}/{repo}/releases/generate-notes",
        "-f",
        f"tag_name={tag}",
        "-f",
        f"target_commitish={sha}",
    ]
    if previous_tag:
        args.extend(["-f", f"previous_tag_name={previous_tag}"])
    args.extend(["--jq", ".body"])
    result = gh(*args, check=False)
    return result.stdout.strip() if result.returncode == 0 else ""


def _escape_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


@dataclass(frozen=True)
class BundledGame:
    """One game entry sorted for the per-app bundled games release table."""

    grade_rank: int
    year: str
    title: str
    game_id: str
    revision: int


def bundled_games_markdown(apps: list[AppProfile] | None = None) -> str:
    """Render collapsible per-app tables of bundled games from each app's catalogue."""
    app_list = apps if apps is not None else built_apps()
    sections: list[str] = []
    for app in app_list:
        catalogue_path = app.assets / "games/catalogue.json"
        catalogue = read_json(catalogue_path)
        grade_rank = {grade: index for index, grade in enumerate(app.grades)}
        rows: list[BundledGame] = []
        for filename in catalogue["games"]:
            game = read_json(app.assets / "games" / filename)
            year = str(game["year"])
            rows.append(
                BundledGame(
                    grade_rank=grade_rank.get(year, len(grade_rank)),
                    year=year,
                    title=str(game["title"]),
                    game_id=str(game["id"]),
                    revision=int(game["revision"]),
                )
            )
        rows.sort(key=lambda row: (row.grade_rank, row.title.casefold(), row.game_id))
        count_label = "1 game" if len(rows) == 1 else f"{len(rows)} games"
        lines = [
            "<details>",
            f"<summary><strong>{_escape_cell(app.name)}</strong> (<code>{app.id}.apk</code> — {count_label})</summary>",
            "",
            "| Grade | Game | Revision |",
            "| --- | --- | --- |",
        ]
        for row in rows:
            lines.append(
                f"| {_escape_cell(row.year)} | {_escape_cell(row.title)} (`{row.game_id}`) | r{row.revision} |"
            )
        lines.extend(["", "</details>"])
        sections.append("\n".join(lines))
    if not sections:
        return ""
    return "## Bundled games\n\n" + "\n\n".join(sections)


def compose_release_notes(
    tag: str,
    sha: str,
    version_code: int,
    version_name: str,
    *,
    is_rolling: bool,
    tag_message: str = "",
    pr_notes: str = "",
    games_markdown: str | None = None,
    built_date: str | None = None,
) -> str:
    short_sha = sha[:7].lower()
    if is_rolling:
        date_text = built_date or datetime.now(UTC).strftime("%Y-%m-%d")
        header = (
            f"Rolling pre-release from `main` (`versionName` `{version_name}`, "
            f"Android `versionCode` `{version_code}`, commit `{short_sha}`, built {date_text})."
        )
    else:
        header = (
            f"Family-signed APKs for **{tag}** (`versionName` `{version_name}`, "
            f"Android `versionCode` `{version_code}`, commit `{short_sha}`)."
        )
    warning = (
        "They contain the games in this repository. Install over the existing app; "
        "uninstalling erases the children's profiles."
    )
    sections = [header, warning]
    if not is_rolling and tag_message.strip():
        sections.append(f"## Highlights\n\n{tag_message.strip()}")
    if pr_notes.strip():
        sections.append(pr_notes.strip())
    games = games_markdown if games_markdown is not None else bundled_games_markdown()
    if games.strip():
        sections.append(games.strip())
    return "\n\n".join(sections) + "\n"


def existing_release(tag: str) -> dict[str, Any] | None:
    result = gh("release", "view", tag, "--json", "body,isDraft,name", check=False)
    if result.returncode != 0:
        return None
    try:
        parsed = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def publish(directory: Path, ref: str, sha: str, version_code: int) -> None:
    check_ref(ref, sha)
    version_name = version_name_for_ref(ref, sha)
    files = sorted(str(apk) for apk in directory.glob("*.apk"))
    if not files:
        raise PublishError(f"{directory}: no APKs to publish")

    if ref != "refs/heads/main":
        tag = ref.removeprefix("refs/tags/")
        existing = existing_release(tag)
        flags = ["--prerelease=false", "--latest"]
        if existing is not None and str(existing.get("body") or "").strip():
            # Preserve hand-written notes on a pre-created draft or edited release.
            has_title = bool(str(existing.get("name") or "").strip())
            upsert_release(
                tag,
                files,
                title=None if has_title else f"WorksheetPlay {tag}",
                notes=None,
                existing=True,
                flags=flags,
            )
            return
        notes = compose_release_notes(
            tag,
            sha,
            version_code,
            version_name,
            is_rolling=False,
            tag_message=tag_annotation(tag),
            pr_notes=generate_pr_notes(tag, sha, find_previous_tag(tag)),
        )
        upsert_release(
            tag,
            files,
            title=f"WorksheetPlay {tag}",
            notes=notes,
            existing=existing is not None,
            flags=flags,
        )
        return

    head = gh("api", "repos/{owner}/{repo}/commits/main", "--jq", ".sha").stdout.strip()
    if head != sha:
        print(f"main has moved on to {head}; its own run publishes {ROLLING}")
        return
    move_tag(ROLLING, sha)
    notes = compose_release_notes(
        ROLLING,
        sha,
        version_code,
        version_name,
        is_rolling=True,
        pr_notes=generate_pr_notes(ROLLING, sha, find_previous_tag(ROLLING)),
    )
    upsert_release(
        ROLLING,
        files,
        title="Latest build of main",
        notes=notes,
        existing=existing_release(ROLLING) is not None,
        flags=["--prerelease", "--latest=false"],
    )


def move_tag(tag: str, sha: str, run: Runner = subprocess.run) -> None:
    lookup = gh("api", f"repos/{{owner}}/{{repo}}/git/ref/tags/{tag}", check=False, run=run)
    if lookup.returncode == 0:
        reference = f"repos/{{owner}}/{{repo}}/git/refs/tags/{tag}"
        gh("api", "-X", "PATCH", reference, "-f", f"sha={sha}", "-F", "force=true", run=run)
    else:
        reference = "repos/{owner}/{repo}/git/refs"
        gh("api", reference, "-f", f"ref=refs/tags/{tag}", "-f", f"sha={sha}", run=run)


def upsert_release(
    tag: str,
    files: list[str],
    title: str | None,
    notes: str | None,
    *,
    existing: bool,
    flags: list[str],
    run: Runner = subprocess.run,
) -> None:
    """Create the release of an existing tag, or upload APKs and update release metadata."""
    notes_file: Path | None = None
    try:
        described: list[str] = []
        if title is not None:
            described.extend(["--title", title])
        if notes is not None:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", suffix=".md", delete=False
            ) as handle:
                handle.write(notes)
                notes_file = Path(handle.name)
            described.extend(["--notes-file", str(notes_file)])
        described.extend(flags)
        if existing:
            gh("release", "upload", tag, *files, "--clobber", run=run)
            gh("release", "edit", tag, "--draft=false", *described, run=run)
        else:
            gh("release", "create", tag, *files, "--verify-tag", *described, run=run)
    finally:
        if notes_file is not None:
            notes_file.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    building = commands.add_parser("build")
    playing = commands.add_parser("build-play")
    publishing = commands.add_parser("publish")
    checking = commands.add_parser("check-ref")
    for command in (building, playing, publishing):
        command.add_argument("directory", type=Path)
        command.add_argument("--version-code", required=True, type=int)
    for command in (building, playing, checking, publishing):
        command.add_argument("--ref", required=True)
        command.add_argument("--sha", required=True)
    args = parser.parse_args()
    try:
        if args.command == "build":
            build(args.directory.resolve(), args.version_code, args.ref, args.sha)
        elif args.command == "build-play":
            build_play(args.directory.resolve(), args.version_code, args.ref, args.sha)
        elif args.command == "check-ref":
            check_ref(args.ref, args.sha)
        else:
            publish(args.directory, args.ref, args.sha, args.version_code)
    except (PublishError, ReleaseError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        print(f"error: {error}\n{error.stderr or ''}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
