"""The shared file lock, and the scripts that a Windows build runs."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from file_lock import lock_file  # noqa: E402


class FileLockTest(unittest.TestCase):
    def test_a_second_holder_waits_until_the_file_is_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x.lock"
            with path.open("a+") as held:
                lock_file(held)
                other = subprocess.Popen(
                    [
                        sys.executable,
                        "-c",
                        "import sys; sys.path.insert(0, sys.argv[1]); from file_lock import *\n"
                        "with open(sys.argv[2], 'a+') as f: lock_file(f)",
                        str(SCRIPTS),
                        str(path),
                    ]
                )
                with self.assertRaises(subprocess.TimeoutExpired):
                    other.wait(timeout=1)
            self.assertEqual(0, other.wait(timeout=30))

    @unittest.skipIf(sys.platform == "win32", "Windows loads them without help")
    def test_the_build_scripts_load_without_the_unix_lock(self) -> None:
        """Windows has no `fcntl`, and the Windows signing job builds the app there."""
        for module in ("release", "read_aloud", "game_art", "heard_clips"):
            with self.subTest(module):
                loaded = subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        "import sys; sys.modules['fcntl'] = None; "
                        f"sys.path.insert(0, sys.argv[1]); import {module}",
                        str(SCRIPTS),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(0, loaded.returncode, loaded.stderr)
