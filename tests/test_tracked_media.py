"""Git holds no recording and no golden picture (docs/adr/0017)."""

import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import tracked_media
from git_env import without_git_variables

REPO = Path(__file__).resolve().parents[1]


class TrackedMediaTest(unittest.TestCase):
    def setUp(self) -> None:
        # For this test's git commands and for tracked_media's own.
        environment = patch.dict(os.environ, without_git_variables(os.environ), clear=True)
        environment.start()
        self.addCleanup(environment.stop)

    def test_this_repository_tracks_none(self) -> None:
        self.assertEqual([], tracked_media.tracked_media(REPO))

    def test_ignored_files_added_by_force_fail(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            git = ["git", "-C", temporary]
            subprocess.run([*git, "init", "-q"], check=True)
            # As on Linux; macOS ignores case and would hide a pattern that does not match.
            subprocess.run([*git, "config", "core.ignorecase", "false"], check=True)
            (root / ".gitignore").write_text("*.mp3\n*.PNG\n")
            media = [
                "app/src/petitsPas/assets/audio/play.mp3",
                "app/src/test/screenshots/home.PNG",
            ]
            for name in [*media, "app/src/main/assets/art/star.webp"]:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(b"x")
            subprocess.run([*git, "add", "-A"], check=True)
            self.assertEqual(0, tracked_media.main([temporary]))
            subprocess.run([*git, "add", "-f", *media], check=True)
            said = io.StringIO()
            with redirect_stderr(said):
                self.assertEqual(1, tracked_media.main([temporary]))
            for name in media:
                self.assertIn(name, said.getvalue())
            self.assertIn("audio_bundles.py push", said.getvalue())


if __name__ == "__main__":
    unittest.main()
