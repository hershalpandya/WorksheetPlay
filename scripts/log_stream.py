"""Follow the device log through one ``adb logcat`` that stays running.

A new ``adb logcat -d`` for each poll costs most of a second on a busy emulator. A thread collects
the lines instead, so a poll costs nothing.
"""

from __future__ import annotations

import subprocess
import threading
from collections.abc import Sequence


class LogStream:
    """The lines a running log command has written so far."""

    def __init__(self, command: Sequence[str]) -> None:
        self._process = subprocess.Popen(
            list(command), stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace"
        )
        self._lines: list[str] = []
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._collect, daemon=True)
        self._thread.start()

    def _collect(self) -> None:
        assert self._process.stdout is not None
        for line in self._process.stdout:
            with self._lock:
                self._lines.append(line.rstrip("\r\n"))

    def lines(self) -> list[str] | None:
        """Every line so far, or None once the command has ended: the log must be read anew."""
        if self._process.poll() is not None:
            return None
        with self._lock:
            return list(self._lines)

    def close(self) -> None:
        self._process.kill()
        self._process.wait()
        self._thread.join(timeout=10)
        if self._process.stdout is not None:
            self._process.stdout.close()
