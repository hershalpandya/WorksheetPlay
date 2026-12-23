"""The followed log, with a local process in place of ``adb logcat``."""

import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from log_stream import LogStream  # noqa: E402


def writing(script: str) -> LogStream:
    return LogStream((sys.executable, "-u", "-c", "import sys, time\n" + script))


class LogStreamTest(unittest.TestCase):
    def wait_for(self, stream: LogStream, wanted: list[str] | None) -> None:
        deadline = time.monotonic() + 10
        while stream.lines() != wanted and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(wanted, stream.lines())

    def test_collects_the_lines_while_the_command_runs(self) -> None:
        stream = writing("print('one'); print('deux é'); time.sleep(30)")
        try:
            self.wait_for(stream, ["one", "deux é"])
        finally:
            stream.close()

    def test_a_command_that_ended_is_no_longer_trusted(self) -> None:
        stream = writing("print('last')")
        try:
            self.wait_for(stream, None)
        finally:
            stream.close()


if __name__ == "__main__":
    unittest.main()
