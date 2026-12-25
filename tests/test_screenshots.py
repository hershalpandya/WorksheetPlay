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
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import screenshots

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
        draw(options["cwd"] / screenshots.RENDERS, **self.pictures)
        return subprocess.CompletedProcess(command, self.returncode)


class Folder(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        # The commit hook runs the tests with GIT_DIR set to this repository.
        clean = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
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

    def test_an_old_commit_can_be_rendered_again(self) -> None:
        script = self.root / "scripts/screenshots.py"
        script.parent.mkdir()
        script.write_text(
            "from pathlib import Path\n"
            f"folder = Path({screenshots.RENDERS!r})\n"
            "folder.mkdir(parents=True)\n"
            "(folder / 'a.png').write_bytes(b'drawn then')\n"
        )
        base = self.commit()
        script.write_text("raise SystemExit('today')\n")
        self.commit()
        before = self.root / "build/before"
        before.mkdir(parents=True)
        screenshots.pictures_from_render(self.root, base, ["a"], before)
        self.assertEqual(b"drawn then", (before / "a.png").read_bytes())
        self.assertEqual(1, len(self.git("worktree", "list").splitlines()))


class ArtifactTest(Folder):
    def api(self, *artifacts: tuple[bytes, bool]) -> Any:
        def answer(endpoint: str) -> bytes:
            if endpoint.endswith("/zip"):
                archive = io.BytesIO()
                with zipfile.ZipFile(archive, "w") as files:
                    files.writestr("a.png", artifacts[int(endpoint.split("/")[-2])][0])
                return archive.getvalue()
            listed = [{"id": i, "expired": expired} for i, (_, expired) in enumerate(artifacts)]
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


if __name__ == "__main__":
    unittest.main()
