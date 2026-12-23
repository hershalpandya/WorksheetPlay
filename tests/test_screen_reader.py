"""The screen reader's protocol, with a local process in place of the device helper."""

import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import screen_reader  # noqa: E402
from screen_reader import ReaderError, ScreenReader  # noqa: E402


def helper(script: str) -> ScreenReader:
    return ScreenReader(
        subprocess.Popen(
            [sys.executable, "-c", "import sys\n" + script],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
    )


# Answers each request with the next reply: a size line, then that many bytes.
ANSWERS = """
for reply in {replies!r}:
    sys.stdin.readline()
    sys.stdout.buffer.write(reply)
    sys.stdout.flush()
sys.stdin.read()
"""


class ScreenReaderTest(unittest.TestCase):
    def test_reads_each_screen_whole(self) -> None:
        screen = '<?xml version="1.0"?><hierarchy text="Écouter\n2" />' * 1400
        body = screen.encode()
        reply = str(len(body)).encode() + b"\n" + body
        reader = helper(ANSWERS.format(replies=[reply, b"0\n", reply]))
        try:
            self.assertEqual(screen, reader.read())
            self.assertIsNone(reader.read())
            self.assertEqual(screen, reader.read())
        finally:
            reader.close()

    def test_a_helper_that_stops_or_talks_nonsense_is_an_error(self) -> None:
        for script in ("sys.stdin.readline()", ANSWERS.format(replies=[b"Exception\n"])):
            reader = helper(script)
            try:
                with self.assertRaises(ReaderError):
                    reader.read()
            finally:
                reader.close()

    def test_a_silent_helper_is_an_error(self) -> None:
        reader = helper("sys.stdin.read()")
        try:
            with (
                mock.patch.object(screen_reader, "READ_SECONDS", 0.2),
                self.assertRaisesRegex(ReaderError, "in time"),
            ):
                reader.read()
        finally:
            reader.close()

    def test_it_cannot_be_built_without_an_sdk(self) -> None:
        with (
            mock.patch.dict("os.environ", {"ANDROID_HOME": ""}),
            self.assertRaisesRegex(ReaderError, "ANDROID_HOME"),
        ):
            ScreenReader.start()


if __name__ == "__main__":
    unittest.main()
