"""Check screenshot fingerprints, their verification and the pull request's picture report."""

import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import screenshots
from git_env import without_git_variables

WHITE = (255, 255, 255, 255)
BLACK = (0, 0, 0, 255)


def png(colour: tuple[int, ...] = WHITE, size: tuple[int, int] = (4, 3), level: int = 6) -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", size, colour).save(out, "PNG", compress_level=level)
    return out.getvalue()


def draw(folder: Path, **pictures: bytes) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in pictures.items():
        (folder / f"{name}.png").write_bytes(data)


class Gradle:
    """Stands in for the Gradle run: draws these pictures and exits with this code."""

    def __init__(self, pictures: dict[str, bytes], returncode: int = 0) -> None:
        self.pictures = pictures
        self.returncode = returncode
        self.environment: dict[str, str] = {}

    def __call__(self, command: list[str], **options: Any) -> subprocess.CompletedProcess[bytes]:
        self.environment = options["env"]
        draw(options["cwd"] / screenshots.PARTS / "testDebug", **self.pictures)
        return subprocess.CompletedProcess(command, self.returncode)


class Folder(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        # The commit hook runs the tests with GIT_DIR set to this repository.
        clean = without_git_variables(os.environ)
        for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"):
            clean.pop(name, None)
        environment = patch.dict(os.environ, clean, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        output = redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)


class FingerprintTest(unittest.TestCase):
    def test_pixels_count_and_compression_does_not(self) -> None:
        self.assertEqual(
            screenshots.fingerprint(png(level=0)), screenshots.fingerprint(png(level=9))
        )
        self.assertNotEqual(screenshots.fingerprint(png()), screenshots.fingerprint(png(BLACK)))

    def test_the_same_bytes_in_another_shape_differ(self) -> None:
        self.assertNotEqual(
            screenshots.fingerprint(png(size=(4, 3))), screenshots.fingerprint(png(size=(3, 4)))
        )

    def test_file_is_sorted_and_reads_back(self) -> None:
        text = screenshots.format_fingerprints({"b": "1" * 64, "a-2": "2" * 64})
        self.assertEqual(f"a-2  {'2' * 64}\nb  {'1' * 64}\n", text)
        self.assertEqual({"a-2": "2" * 64, "b": "1" * 64}, screenshots.parse_fingerprints(text))

    def test_a_damaged_file_is_refused(self) -> None:
        line = f"a  {'0' * 64}\n"
        for text in (line + line, "a 1234\n", "<<<<<<< HEAD\n"):
            with self.subTest(text=text), self.assertRaises(screenshots.ScreenshotError):
                screenshots.parse_fingerprints(text)


class VerifyAndRecordTest(Folder):
    def setUp(self) -> None:
        super().setUp()
        self.file = self.root / screenshots.FINGERPRINTS
        self.file.parent.mkdir(parents=True)

    def recorded(self, **pictures: bytes) -> str:
        screenshots.record(self.root, Gradle(pictures))
        return self.file.read_text()

    def test_record_then_verify_passes_with_the_starter_games(self) -> None:
        self.recorded(a=png(), b=png(BLACK))
        gradle = Gradle({"a": png(), "b": png(BLACK)})
        screenshots.verify(self.root, gradle)
        self.assertEqual("1", gradle.environment["APPFORKIDS_TEST_STARTERS"])

    def test_verify_names_every_changed_missing_and_extra_screen(self) -> None:
        self.recorded(same=png(), edited=png(), gone=png())
        with self.assertRaises(screenshots.ScreenshotError) as failure:
            screenshots.verify(
                self.root, Gradle({"same": png(), "edited": png(BLACK), "new": png()})
            )
        message = str(failure.exception)
        self.assertIn("changed  edited", message)
        self.assertIn("missing  gone", message)
        self.assertIn("extra    new", message)
        self.assertNotIn("  same", message)

    def test_pictures_of_an_earlier_run_are_never_read(self) -> None:
        self.recorded(a=png(), old=png())
        self.assertNotIn("old", self.recorded(a=png()))

    def test_a_failed_run_leaves_the_file_alone(self) -> None:
        before = self.recorded(a=png())
        for gradle in (Gradle({"a": png(BLACK)}, returncode=1), Gradle({})):
            with self.assertRaises(screenshots.ScreenshotError):
                screenshots.record(self.root, gradle)
            self.assertEqual(before, self.file.read_text())
            self.assertFalse((self.root / screenshots.COMPLETE).exists())
        with self.assertRaises(screenshots.ScreenshotError):
            screenshots.verify(self.root, Gradle({"a": png()}, returncode=1))

    def test_a_folder_that_cannot_be_emptied_stops_the_run(self) -> None:
        renders = self.root / screenshots.RENDERS
        renders.parent.mkdir(parents=True)
        renders.write_text("not a folder")
        gradle = Gradle({"a": png()})
        with self.assertRaisesRegex(screenshots.ScreenshotError, "Cannot empty"):
            screenshots.render(self.root, gradle)
        self.assertEqual({}, gradle.environment)

    def test_a_screen_drawn_by_two_test_tasks_fails(self) -> None:
        def two_tasks(command: list[str], **options: Any) -> subprocess.CompletedProcess[bytes]:
            for task in ("testCoverage", "testDebug"):
                draw(options["cwd"] / screenshots.PARTS / task, a=png())
            return subprocess.CompletedProcess(command, 0)

        with self.assertRaisesRegex(screenshots.ScreenshotError, "Two test tasks draw a"):
            screenshots.verify(self.root, two_tasks)


class ChangedScreensTest(unittest.TestCase):
    def test_only_what_the_branch_changed_counts(self) -> None:
        base = {"edited": "1", "by-main": "1", "removed": "1", "removed-by-main": "1", "same": "1"}
        main = {"edited": "1", "by-main": "2", "removed": "1", "same": "1", "new-on-main": "1"}
        renders = {
            "edited": "3",
            "by-main": "2",
            "same": "1",
            "new-on-main": "1",
            "added": "1",
        }
        differences = screenshots.changed_screens(base, main, renders, complete=True)
        self.assertEqual(screenshots.Differences(["edited"], ["removed"], ["added"]), differences)

    def test_after_a_failed_run_nothing_counts_as_removed(self) -> None:
        differences = screenshots.changed_screens({"a": "1"}, {"a": "1"}, {}, complete=False)
        self.assertFalse(differences)


class ReportTest(Folder):
    def test_shows_before_after_and_difference_and_escapes_text(self) -> None:
        draw(self.root / "before", edited=png(), gone=png())
        draw(self.root / "after", edited=png(BLACK), added=png())
        output = self.root / "report.html"
        screenshots.report(
            self.root / "before",
            self.root / "after",
            screenshots.Differences(["edited"], ["gone", "<lost>"], ["added"]),
            output,
            "<script>",
        )
        page = output.read_text()
        sections = dict(re.findall(r"<h2>(.*?)</h2><div>(.*?)</div>", page))
        captions = {
            title: re.findall(r"<figcaption>(.*?)</figcaption>", body)
            for title, body in sections.items()
        }
        self.assertEqual(["Before", "After", "Difference"], captions["Changed: edited"])
        self.assertEqual(["After"], captions["New: added"])
        self.assertEqual(["Before"], captions["Removed: gone"])
        self.assertIn("Picture unavailable", sections["Removed: &lt;lost&gt;"])
        self.assertNotIn("<script>", page)
        self.assertNotIn("<lost>", page)
        self.assertNotRegex(page, r'src="(?!data:)')

    def test_one_changed_pixel_stays_visible_when_shrunk(self) -> None:
        before = Image.new("RGBA", (3600, 2400), WHITE)
        after = before.copy()
        after.putpixel((1801, 1201), BLACK)
        shown = screenshots.difference(before, after)
        colours = shown.getcolors()
        assert colours is not None
        self.assertIn((220, 0, 0), [colour for _, colour in colours])


class GitTest(Folder):
    def git(self, *arguments: str) -> str:
        return screenshots.git(self.root, *arguments).decode().strip()

    def commit(self) -> str:
        self.git("add", "-A")
        self.git("commit", "-qm", "change", "--allow-empty")
        return self.git("rev-parse", "HEAD")

    def setUp(self) -> None:
        super().setUp()
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "core.hooksPath", os.devnull)
        (self.root / ".gitignore").write_text("**/build/\n")

    def test_a_commit_from_before_the_file_is_read_from_its_pictures(self) -> None:
        draw(self.root / screenshots.GOLDENS, a=png())
        old = self.commit()
        file = self.root / screenshots.FINGERPRINTS
        file.write_text(f"a  {'0' * 64}\n")
        new = self.commit()
        self.assertEqual(
            {"a": screenshots.fingerprint(png())}, screenshots.commit_fingerprints(self.root, old)
        )
        self.assertEqual({"a": "0" * 64}, screenshots.commit_fingerprints(self.root, new))
        with self.assertRaises(screenshots.ScreenshotError):
            screenshots.commit_fingerprints(self.root, "0" * 40)

    def test_pull_request_report_and_its_outputs(self) -> None:
        draw(self.root / screenshots.GOLDENS, edited=png(), same=png())
        base = self.commit()
        draw(self.root / screenshots.RENDERS, edited=png(BLACK), same=png())
        (self.root / screenshots.COMPLETE).touch()
        outputs = self.root / "outputs"
        os.environ["GITHUB_OUTPUT"] = str(outputs)
        os.environ["GITHUB_STEP_SUMMARY"] = str(self.root / "summary")
        report = self.root / "report.html"
        screenshots.pr_report(self.root, base, base, report, "owner/name")
        self.assertEqual("changed=1\nnames=edited\n", outputs.read_text())
        self.assertIn("changed: `edited`", (self.root / "summary").read_text())
        self.assertIn("Changed: edited", report.read_text())
        self.assertNotIn("unavailable", report.read_text())

    def test_no_report_when_no_screen_changed(self) -> None:
        draw(self.root / screenshots.GOLDENS, a=png())
        base = self.commit()
        draw(self.root / screenshots.RENDERS, a=png())
        report = self.root / "report.html"
        screenshots.pr_report(self.root, base, base, report, "owner/name")
        self.assertFalse(report.exists())

    def old_commit(self, **recorded: str) -> str:
        """A commit whose tests draw « a » and « b » and then fail, with this fingerprint file."""
        script = self.root / "scripts/screenshots.py"
        script.parent.mkdir()
        script.write_text(
            "from pathlib import Path\n"
            f"folder = Path({screenshots.RENDERS!r})\n"
            "folder.mkdir(parents=True)\n"
            f"(folder / 'a.png').write_bytes({png()!r})\n"
            f"(folder / 'b.png').write_bytes({png()!r})\n"
            "raise SystemExit(1)\n"
        )
        file = self.root / screenshots.FINGERPRINTS
        file.parent.mkdir(parents=True)
        file.write_text(screenshots.format_fingerprints(recorded))
        commit = self.commit()
        script.write_text("raise SystemExit('today')\n")
        self.commit()
        return commit

    def test_a_render_again_keeps_only_what_that_commit_recorded(self) -> None:
        wanted = {"a": screenshots.fingerprint(png()), "b": "0" * 64, "c": "0" * 64}
        base = self.old_commit(**wanted)
        before = self.root / "build/before"
        before.mkdir(parents=True)
        unusable = screenshots.pictures_from_render(self.root, base, wanted, before)
        self.assertEqual(["b", "c"], unusable)
        self.assertEqual(["a.png"], [path.name for path in before.iterdir()])
        self.assertEqual(1, len(self.git("worktree", "list").splitlines()))

    def locked_commit(self, pull_exit: int) -> str:
        """A commit that keeps its recordings in bundles, and can draw « a » only once pulled."""
        scripts = self.root / "scripts"
        scripts.mkdir()
        (scripts / "audio_bundles.py").write_text(
            f"from pathlib import Path\nPath('pulled').touch()\nraise SystemExit({pull_exit})\n"
        )
        (scripts / "screenshots.py").write_text(
            "from pathlib import Path\n"
            "assert Path('pulled').exists()\n"
            f"folder = Path({screenshots.RENDERS!r})\n"
            "folder.mkdir(parents=True)\n"
            f"(folder / 'a.png').write_bytes({png()!r})\n"
        )
        lock = self.root / "app/src/petitsPas/audio-bundles.json"
        lock.parent.mkdir(parents=True)
        lock.write_text("{}")
        return self.commit()

    def test_a_render_again_downloads_the_recordings_of_a_locked_commit(self) -> None:
        wanted = {"a": screenshots.fingerprint(png())}
        base = self.locked_commit(0)
        before = self.root / "build/before"
        before.mkdir(parents=True)
        self.assertEqual([], screenshots.pictures_from_render(self.root, base, wanted, before))

    def test_a_render_again_stops_when_the_recordings_cannot_be_downloaded(self) -> None:
        base = self.locked_commit(1)
        with self.assertRaisesRegex(screenshots.ScreenshotError, "recordings"):
            screenshots.pictures_from_render(self.root, base, {}, self.root)
        self.assertEqual(1, len(self.git("worktree", "list").splitlines()))

    def test_without_a_usable_artifact_the_commit_is_rendered_again(self) -> None:
        wanted = {"a": screenshots.fingerprint(png())}
        base = self.old_commit(**wanted)
        before = self.root / "build/before"
        before.mkdir(parents=True)

        def api(endpoint: str) -> bytes:
            if endpoint.endswith("/zip"):
                return b"not a zip"
            listed = [{"id": 1, "expired": False, "workflow_run": MAIN_RUN}]
            return json.dumps({"artifacts": listed}).encode()

        with redirect_stderr(io.StringIO()):
            unusable = screenshots.before_pictures(
                self.root, base, wanted, before, "owner/name", api
            )
        self.assertEqual([], unusable)
        self.assertEqual(png(), (before / "a.png").read_bytes())


MAIN_RUN = {"head_branch": "main", "repository_id": 7, "head_repository_id": 7}


class ArtifactTest(Folder):
    def api(self, *artifacts: tuple[bytes, bool]) -> Any:
        def answer(endpoint: str) -> bytes:
            if endpoint.endswith("/zip"):
                archive = io.BytesIO()
                with zipfile.ZipFile(archive, "w") as files:
                    files.writestr("a.png", artifacts[int(endpoint.split("/")[-2])][0])
                return archive.getvalue()
            listed = [
                {"id": i, "expired": expired, "workflow_run": MAIN_RUN}
                for i, (_, expired) in enumerate(artifacts)
            ]
            return json.dumps({"artifacts": listed}).encode()

        return answer

    def fetch(self, *artifacts: tuple[bytes, bool]) -> bool:
        wanted = {"a": screenshots.fingerprint(png())}
        return screenshots.pictures_from_artifact(
            "owner/name", "abc", wanted, self.root, self.api(*artifacts)
        )

    def test_only_the_recorded_pixels_are_believed(self) -> None:
        self.assertFalse(self.fetch((png(BLACK), False), (png(), True)))
        self.assertFalse((self.root / "a.png").exists())
        self.assertTrue(self.fetch((png(), False), (png(BLACK), False)))
        self.assertEqual(png(), (self.root / "a.png").read_bytes())

    def test_only_artifacts_of_this_repositorys_main_are_downloaded(self) -> None:
        wanted = {"a": screenshots.fingerprint(png())}
        asked = []
        for run in (
            {**MAIN_RUN, "head_repository_id": 8},
            {**MAIN_RUN, "head_branch": "topic"},
            {"head_branch": "main"},
            None,
        ):

            def api(endpoint: str, run: Any = run) -> bytes:
                asked.append(endpoint)
                listed = [{"id": 1, "expired": False, "workflow_run": run}]
                return json.dumps({"artifacts": listed}).encode()

            self.assertFalse(
                screenshots.pictures_from_artifact("owner/name", "abc", wanted, self.root, api)
            )
        self.assertFalse([endpoint for endpoint in asked if endpoint.endswith("/zip")])

    def test_an_unreadable_artifact_gives_way_to_the_next(self) -> None:
        # The newest is tried first: not a picture, then a cut-off one, then the good one.
        with redirect_stderr(io.StringIO()):
            self.assertTrue(
                self.fetch((png(), False), (png()[:40], False), (b"not a picture", False))
            )
            self.assertFalse(self.fetch((b"not a picture", False)))


if __name__ == "__main__":
    unittest.main()
