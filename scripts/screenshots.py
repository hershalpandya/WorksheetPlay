#!/usr/bin/env python3
"""Check every screen against its fingerprint, and show what a pull request changed.

The screenshot tests draw each screen into app/build/outputs/screenshots/. Git holds one SHA-256 of
each picture's decoded pixels, in app/src/test/screenshot-fingerprints.txt, and never the pictures.
See docs/quality-practices.md#screenshot-tests.

  verify     render every screen and fail on a changed, missing or extra one
  record     render every screen and rewrite the fingerprint file
  render     render every screen only
  report     write one HTML page from a folder of "before" and one of "after" pictures
  pr-report  in CI, find what a pull request changed, fetch "before" pictures and report them
"""

import argparse
import base64
import hashlib
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops

REPO = Path(__file__).resolve().parents[1]
FINGERPRINTS = "app/src/test/screenshot-fingerprints.txt"
# Where the screenshots were before git held only their fingerprints.
GOLDENS = "app/src/test/screenshots"
RENDERS = "app/build/outputs/screenshots"
# Each test task draws into its own folder here, so two tasks cannot overwrite one screen.
PARTS = "app/build/outputs/screenshot-parts"
# Written only when every screenshot test passed, so a missing picture means a removed screen.
COMPLETE = "app/build/outputs/screenshots.complete"

NAME = re.compile(r"[A-Za-z0-9._-]+")
LINE = re.compile(r"([A-Za-z0-9._-]+)  ([0-9a-f]{64})")

# The report shrinks pictures to this box, so a change of every screen still opens in a browser.
REPORT_SIZE = (900, 1200)


class ScreenshotError(Exception):
    pass


Runner = Callable[..., "subprocess.CompletedProcess[bytes]"]
Api = Callable[[str], bytes]

# What reading a downloaded zip and its pictures raises when the data is bad.
UNREADABLE = (
    OSError,  # includes PIL.UnidentifiedImageError and truncated pictures
    ValueError,
    SyntaxError,
    RuntimeError,
    zipfile.BadZipFile,
    zlib.error,
    Image.DecompressionBombError,
    subprocess.CalledProcessError,
)


def fingerprint(picture: bytes) -> str:
    """Hash a picture's size and decoded RGBA pixels, not the way its file is compressed."""
    with Image.open(io.BytesIO(picture)) as image:
        rgba = image.convert("RGBA")
    digest = hashlib.sha256(f"{rgba.width}x{rgba.height}\n".encode())
    digest.update(rgba.tobytes())
    return digest.hexdigest()


def checked_name(name: str) -> str:
    if not NAME.fullmatch(name):
        raise ScreenshotError(f"Unexpected screenshot name: {name!r}")
    return name


def folder_fingerprints(folder: Path) -> dict[str, str]:
    return {
        checked_name(path.stem): fingerprint(path.read_bytes()) for path in folder.glob("*.png")
    }


def format_fingerprints(fingerprints: dict[str, str]) -> str:
    return "".join(f"{name}  {fingerprints[name]}\n" for name in sorted(fingerprints))


def parse_fingerprints(text: str) -> dict[str, str]:
    fingerprints: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), 1):
        match = LINE.fullmatch(line)
        if not match:
            raise ScreenshotError(f"{FINGERPRINTS}:{number}: not « name  sha256 »: {line!r}")
        if match[1] in fingerprints:
            raise ScreenshotError(f"{FINGERPRINTS}:{number}: {match[1]} is listed twice")
        fingerprints[match[1]] = match[2]
    return fingerprints


@dataclass(frozen=True)
class Differences:
    changed: list[str]
    # In the file, but no test drew it.
    missing: list[str]
    # Drawn, but not in the file.
    extra: list[str]

    def __bool__(self) -> bool:
        return bool(self.changed or self.missing or self.extra)

    def groups(self) -> list[tuple[str, list[str]]]:
        """For a pull request's report, where extra screens are new and missing ones removed."""
        return [("Changed", self.changed), ("New", self.extra), ("Removed", self.missing)]

    def names(self) -> list[str]:
        return [name for _, names in self.groups() for name in names]


def compare(expected: dict[str, str], actual: dict[str, str]) -> Differences:
    return Differences(
        sorted(name for name in expected.keys() & actual if expected[name] != actual[name]),
        sorted(expected.keys() - actual.keys()),
        sorted(actual.keys() - expected.keys()),
    )


def changed_screens(
    base: dict[str, str], main: dict[str, str], renders: dict[str, str], complete: bool
) -> Differences:
    """What a pull request changes: renders that differ from the commit it started from.

    CI renders the merge with main, so a screen that only looks as it now does on main was changed
    there, not by the pull request. After a failed test run a picture may be missing only because its
    test stopped early, so nothing counts as removed.
    """
    names = [
        name
        for name in sorted(base.keys() | renders.keys())
        if renders.get(name) != base.get(name) and renders.get(name) != main.get(name)
    ]
    return Differences(
        [name for name in names if name in base and name in renders],
        [name for name in names if name not in renders and complete],
        [name for name in names if name not in base],
    )


def remove_folder(folder: Path) -> None:
    """Delete a folder of pictures. A picture left behind would pass for a freshly drawn one."""
    try:
        shutil.rmtree(folder)
    except FileNotFoundError:
        pass
    except OSError as error:
        raise ScreenshotError(f"Cannot empty {folder}: {error}") from error


def gather(parts: Path, renders: Path) -> None:
    """Put every test task's pictures in one folder."""
    renders.mkdir(parents=True, exist_ok=True)
    for picture in sorted(parts.glob("*/*.png")):
        if (renders / picture.name).exists():
            raise ScreenshotError(f"Two test tasks draw {picture.stem}; rename one of the screens")
        shutil.copy(picture, renders)


def render(repo: Path, run: Runner = subprocess.run) -> Path:
    """Run the screenshot tests into empty folders and return one; raise if any test fails."""
    renders = repo / RENDERS
    remove_folder(renders)
    remove_folder(repo / PARTS)
    (repo / COMPLETE).unlink(missing_ok=True)
    wrapper = "gradlew.bat" if os.name == "nt" else "gradlew"
    command = [str(repo / wrapper), ":app:renderScreenshots", "--continue"]
    if os.environ.get("CI"):
        command.append("--no-daemon")
    result = run(command, cwd=repo, env={**os.environ, "APPFORKIDS_TEST_STARTERS": "1"})
    # Also after a failure: a pull request's report shows what was drawn.
    gather(repo / PARTS, renders)
    if result.returncode != 0:
        raise ScreenshotError("The screenshot tests failed; see Gradle's output above.")
    if not any(renders.glob("*.png")):
        raise ScreenshotError(f"The tests passed but drew nothing into {RENDERS}")
    (repo / COMPLETE).touch()
    return renders


def verify(repo: Path, run: Runner = subprocess.run) -> None:
    renders = render(repo, run)
    file = repo / FINGERPRINTS
    expected = parse_fingerprints(file.read_text(encoding="utf-8"))
    differences = compare(expected, folder_fingerprints(renders))
    if not differences:
        print(f"All {len(expected)} screenshots match {FINGERPRINTS}")
        return
    lines = [f"Screenshots differ from {FINGERPRINTS}:"]
    lines += [f"  changed  {name}" for name in differences.changed]
    lines += [f"  missing  {name} (listed, but no test drew it)" for name in differences.missing]
    lines += [f"  extra    {name} (drawn, but not listed)" for name in differences.extra]
    lines.append(f"Look at them in {RENDERS}/. If every change is intended, run:")
    lines.append("  uv run --locked python scripts/screenshots.py record")
    raise ScreenshotError("\n".join(lines))


def record(repo: Path, run: Runner = subprocess.run) -> None:
    fingerprints = folder_fingerprints(render(repo, run))
    file = repo / FINGERPRINTS
    temporary = file.with_name(file.name + ".tmp")
    temporary.write_text(format_fingerprints(fingerprints), encoding="utf-8", newline="\n")
    temporary.replace(file)
    print(f"Recorded {len(fingerprints)} screenshots in {FINGERPRINTS}")


def data_uri(image: Image.Image) -> str:
    out = io.BytesIO()
    image.save(out, "WEBP", quality=85)
    return "data:image/webp;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def shrunk(image: Image.Image) -> Image.Image:
    copy = image.copy()
    copy.thumbnail(REPORT_SIZE)
    return copy


def difference(before: Image.Image, after: Image.Image) -> Image.Image:
    """The new picture, faded, with every pixel that differs in red."""
    size = (max(before.width, after.width), max(before.height, after.height))
    canvases = []
    for image in (before, after):
        canvas = Image.new("RGBA", size)
        canvas.paste(image, (0, 0))
        canvases.append(canvas)
    bands = ImageChops.difference(*canvases).split()
    mask = bands[0]
    for band in bands[1:]:
        mask = ImageChops.lighter(mask, band)
    mask = mask.point(lambda value: 255 if value else 0)
    faded = Image.blend(Image.new("RGB", size, "white"), canvases[1].convert("RGB"), 0.3)
    faded = shrunk(faded)
    # Averaging then keeping anything above zero: a single changed pixel survives the shrinking.
    small = mask.convert("F").resize(faded.size, Image.Resampling.BOX)
    small = small.point(lambda value: value * 255).convert("L")
    faded.paste((220, 0, 0), (0, 0), small)
    return faded


def read_picture(path: Path) -> Image.Image | None:
    if not path.is_file():
        return None
    with Image.open(path) as image:
        return image.convert("RGBA")


def figure(caption: str, image: Image.Image | None) -> str:
    body = (
        f'<img loading="lazy" alt="{html.escape(caption)}" src="{data_uri(image)}">'
        if image
        else "<p>Picture unavailable.</p>"
    )
    return f"<figure><figcaption>{html.escape(caption)}</figcaption>{body}</figure>"


def report(
    before: Path, after: Path, differences: Differences, output: Path, note: str = ""
) -> None:
    """Write one self-contained page: before, after and difference of each changed screen."""
    total = len(differences.names())
    parts = [
        '<!doctype html><html lang="en"><meta charset="utf-8">',
        "<title>Screenshot changes</title>",
        "<style>body{font:16px system-ui,sans-serif;margin:24px;background:#eee;color:#111}"
        "div{display:flex;gap:16px;align-items:flex-start}figure{margin:0;flex:1;min-width:0}"
        "img{max-width:100%;border:1px solid #999;background:#fff}</style>",
        f"<h1>Screenshot changes: {total}</h1>",
    ]
    if note:
        parts.append(f"<p><strong>{html.escape(note)}</strong></p>")
    for title, names in differences.groups():
        for name in names:
            parts.append(f"<h2>{title}: {html.escape(name)}</h2><div>")
            old = read_picture(before / f"{name}.png")
            new = read_picture(after / f"{name}.png")
            if title != "New":
                parts.append(figure("Before", shrunk(old) if old else None))
            if title != "Removed":
                parts.append(figure("After", shrunk(new) if new else None))
            if title == "Changed" and old and new:
                parts.append(figure("Difference", difference(old, new)))
            parts.append("</div>")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(parts) + "</html>\n", encoding="utf-8")


def git(repo: Path, *arguments: str) -> bytes:
    try:
        return subprocess.run(["git", *arguments], cwd=repo, check=True, capture_output=True).stdout
    except subprocess.CalledProcessError as error:
        message = error.stderr.decode(errors="replace").strip()
        raise ScreenshotError(f"git {' '.join(arguments)}: {message}") from error


def has_fingerprint_file(repo: Path, commit: str) -> bool:
    return bool(git(repo, "ls-tree", "--name-only", commit, "--", FINGERPRINTS))


def golden_paths(repo: Path, commit: str) -> dict[str, str]:
    paths = git(repo, "ls-tree", "--name-only", commit, "--", f"{GOLDENS}/").decode().splitlines()
    return {checked_name(Path(path).stem): path for path in paths if path.endswith(".png")}


def commit_fingerprints(repo: Path, commit: str) -> dict[str, str]:
    """The screenshots of a commit, from its fingerprint file or, before that, its PNGs."""
    if has_fingerprint_file(repo, commit):
        return parse_fingerprints(git(repo, "show", f"{commit}:{FINGERPRINTS}").decode("utf-8"))
    fingerprints = {
        name: fingerprint(git(repo, "show", f"{commit}:{path}"))
        for name, path in golden_paths(repo, commit).items()
    }
    if not fingerprints:
        raise ScreenshotError(f"{commit} has neither {FINGERPRINTS} nor {GOLDENS}/")
    return fingerprints


def pictures_from_git(repo: Path, commit: str, names: list[str], folder: Path) -> None:
    paths = golden_paths(repo, commit)
    for name in names:
        (folder / f"{name}.png").write_bytes(git(repo, "show", f"{commit}:{paths[name]}"))


def gh_api(endpoint: str) -> bytes:
    return subprocess.run(["gh", "api", endpoint], check=True, capture_output=True).stdout


def from_main(run: Mapping[str, object]) -> bool:
    """Whether a run belongs to this repository's main; a fork can have a main of its own."""
    return (
        run.get("head_branch") == "main"
        and run.get("repository_id") is not None
        and run.get("head_repository_id") == run["repository_id"]
    )


def pictures_from_artifact(
    repository: str, commit: str, wanted: dict[str, str], folder: Path, api: Api = gh_api
) -> bool:
    """Take the pictures from the artifact main's run saved, if it still holds exactly these.

    Anyone's workflow can name an artifact, a fork's pull request too. Those are not even downloaded:
    a huge one would stop this check.
    """
    listing = json.loads(
        api(f"repos/{repository}/actions/artifacts?name=screenshots-{commit}&per_page=100")
    )
    artifacts = sorted(
        (
            item
            for item in listing["artifacts"]
            if not item["expired"] and from_main(item.get("workflow_run") or {})
        ),
        key=lambda item: int(item["id"]),
        reverse=True,
    )
    for artifact in artifacts:
        try:
            archive = api(f"repos/{repository}/actions/artifacts/{int(artifact['id'])}/zip")
            with zipfile.ZipFile(io.BytesIO(archive)) as files:
                pictures = {name: files.read(f"{name}.png") for name in wanted}
            # Only the recorded pixels are believed.
            usable = {name: fingerprint(data) for name, data in pictures.items()} == wanted
        except (KeyError, *UNREADABLE) as error:
            print(f"Artifact {artifact['id']} is unusable: {error!r}", file=sys.stderr)
            continue
        if usable:
            for name, data in pictures.items():
                (folder / f"{name}.png").write_bytes(data)
            return True
    return False


def pull_recordings(worktree: Path, run: Runner = subprocess.run) -> None:
    """Fetch an older commit's recordings, which its build needs, through the shared downloads.

    A commit without a lock file still has its MP3s in git, or has none.
    """
    if not any(worktree.glob("app/src/*/audio-bundles.json")):
        return
    # That commit's own script, which reads that commit's lock.
    result = run([sys.executable, str(worktree / "scripts/audio_bundles.py"), "pull"], cwd=worktree)
    if result.returncode != 0:
        raise ScreenshotError("Could not download that commit's recordings; see the output above.")


def pictures_from_render(
    repo: Path,
    commit: str,
    wanted: dict[str, str],
    folder: Path,
    run: Runner = subprocess.run,
) -> list[str]:
    """Draw an older commit's screens again, in a temporary worktree with its own tests.

    Returns the screens that could not be drawn as that commit recorded them.
    """
    unusable = []
    with tempfile.TemporaryDirectory() as temporary:
        worktree = Path(temporary) / "base"
        git(repo, "worktree", "add", "--detach", str(worktree), commit)
        try:
            pull_recordings(worktree, run)
            # A failing test there still leaves the other pictures, each checked below.
            run([sys.executable, str(worktree / "scripts/screenshots.py"), "render"], cwd=worktree)
            for name, recorded in sorted(wanted.items()):
                picture = worktree / RENDERS / f"{name}.png"
                try:
                    matches = fingerprint(picture.read_bytes()) == recorded
                except UNREADABLE:
                    matches = False
                if matches:
                    shutil.copy(picture, folder)
                else:
                    unusable.append(name)
        finally:
            git(repo, "worktree", "remove", "--force", str(worktree))
    return unusable


def before_pictures(
    repo: Path,
    commit: str,
    wanted: dict[str, str],
    folder: Path,
    repository: str,
    api: Api = gh_api,
) -> list[str]:
    """Fill the folder with a commit's pictures; return the screens that have none."""
    if not wanted:
        return []
    if not has_fingerprint_file(repo, commit):
        pictures_from_git(repo, commit, sorted(wanted), folder)
        return []
    try:
        if pictures_from_artifact(repository, commit, wanted, folder, api):
            return []
    except (KeyError, *UNREADABLE) as error:
        print(f"Could not list the artifacts of {commit}: {error!r}", file=sys.stderr)
    print(f"No usable artifact for {commit}; rendering it again", flush=True)
    return pictures_from_render(repo, commit, wanted, folder)


def append(variable: str, text: str) -> None:
    """Add to the file GitHub Actions names in this variable, when running there."""
    path = os.environ.get(variable)
    if path:
        with open(path, "a", encoding="utf-8") as file:
            file.write(text)


def summary(differences: Differences) -> str:
    lines = [f"### Screens this pull request changes: {len(differences.names())}", ""]
    for title, names in differences.groups():
        lines += [f"- {title.lower()}: `{name}`" for name in names]
    return "\n".join(lines) + "\n"


def pr_report(repo: Path, base: str, main: str, output: Path, repository: str) -> None:
    renders = repo / RENDERS
    if not any(renders.glob("*.png")):
        print("No pictures were drawn, so there is nothing to report.")
        return
    complete = (repo / COMPLETE).exists()
    base_fingerprints = commit_fingerprints(repo, base)
    differences = changed_screens(
        base_fingerprints,
        commit_fingerprints(repo, main),
        folder_fingerprints(renders),
        complete,
    )
    names = differences.names()
    append("GITHUB_OUTPUT", f"changed={len(names)}\nnames={' '.join(names)}\n")
    append("GITHUB_STEP_SUMMARY", summary(differences))
    print(summary(differences))
    if not names:
        return
    note = "" if complete else "Some tests failed, so pictures may be missing."
    with tempfile.TemporaryDirectory() as temporary:
        before = Path(temporary)
        wanted = {
            name: base_fingerprints[name] for name in differences.changed + differences.missing
        }
        try:
            unusable = before_pictures(repo, base, wanted, before, repository)
            if unusable:
                note += f" No “before” picture matching its fingerprint: {', '.join(unusable)}."
        except ScreenshotError as error:
            print(error, file=sys.stderr)
            note += " Some “before” pictures could not be made; see the job log."
        report(before, renders, differences, output, note.strip())


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("verify", "record", "render"):
        commands.add_parser(name)
    pictures = commands.add_parser("report")
    pictures.add_argument("--before", required=True, type=Path)
    pictures.add_argument("--after", required=True, type=Path)
    pictures.add_argument("--output", required=True, type=Path)
    pull_request = commands.add_parser("pr-report")
    pull_request.add_argument("--base", required=True, help="commit the branch started from")
    pull_request.add_argument("--main", required=True, help="main's commit in the merge")
    pull_request.add_argument("--repository", required=True, help="owner/name on GitHub")
    pull_request.add_argument("--output", required=True, type=Path)
    options = parser.parse_args(arguments)
    try:
        if options.command == "verify":
            verify(REPO)
        elif options.command == "record":
            record(REPO)
        elif options.command == "render":
            render(REPO)
        elif options.command == "report":
            differences = compare(
                folder_fingerprints(options.before), folder_fingerprints(options.after)
            )
            report(options.before, options.after, differences, options.output)
        else:
            pr_report(REPO, options.base, options.main, options.output, options.repository)
    except ScreenshotError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
