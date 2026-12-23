"""Read the screen of an emulator from one helper that stays running, not one process per read.

``uiautomator dump`` starts a new Android process each time, which is most of its cost. The
helper (``screen_reader_device/ScreenReader.java``) holds one UiAutomation connection and writes
the same XML on request. It is built here with the SDK's ``javac`` and ``d8`` and pushed to
``/data/local/tmp``; no APK holds it. A device allows one UiAutomation connection, so while the
helper runs ``uiautomator dump`` fails: close the reader before falling back to it.
"""

from __future__ import annotations

import os
import select
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "screen_reader_device" / "ScreenReader.java"
DEVICE_JAR = "/data/local/tmp/appforkids-screen-reader.jar"
DEVICE_XML = "/data/local/tmp/appforkids-screen-reader.xml"
# The platform classes behind ``uiautomator dump``, already on the device.
PLATFORM_JAR = "/system/framework/uiautomator.jar"
START_SECONDS = 30
# The helper gives up on a busy screen after 10 s; a slow traversal comes on top.
READ_SECONDS = 30


class ReaderError(Exception):
    """The helper cannot be built or started, or stopped answering."""


def _run(*command: str) -> str:
    try:
        return subprocess.run(
            command, capture_output=True, text=True, check=True, timeout=120
        ).stdout
    except subprocess.CalledProcessError as error:
        raise ReaderError(f"{Path(command[0]).name}: {error.stderr.strip()[:300]}") from error
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ReaderError(f"{Path(command[0]).name}: {error}") from error


def build(folder: Path, sdk: Path) -> Path:
    """Compile and dex the helper into ``folder`` with the newest platform and build tools."""
    platforms = sorted(sdk.glob("platforms/android-*/android.jar"))
    dexers = sorted(sdk.glob("build-tools/*/d8"))
    java_home = os.environ.get("JAVA_HOME")
    javac = str(Path(java_home) / "bin" / "javac") if java_home else shutil.which("javac")
    if not platforms or not dexers or not javac:
        raise ReaderError("the helper needs javac, an SDK platform and build tools")
    classes = folder / "classes"
    _run(javac, "--release", "11", "-cp", str(platforms[-1]), "-d", str(classes), str(SOURCE))
    jar = folder / "screen-reader.jar"
    compiled = sorted(str(path) for path in classes.glob("*.class"))
    _run(str(dexers[-1]), "--lib", str(platforms[-1]), "--output", str(jar), *compiled)
    return jar


class ScreenReader:
    """One running helper: ``read`` returns the screen as ``uiautomator dump`` writes it."""

    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        self._process = process
        self._buffer = b""

    @classmethod
    def start(cls) -> ScreenReader:
        sdk = os.environ.get("ANDROID_HOME")
        if not sdk:
            raise ReaderError("ANDROID_HOME is not set")
        if not _run("adb", "get-serialno").startswith("emulator-"):
            raise ReaderError("the helper runs on emulators only")
        with tempfile.TemporaryDirectory() as folder:
            _run("adb", "push", str(build(Path(folder), Path(sdk))), DEVICE_JAR)
        command = (
            f"CLASSPATH={DEVICE_JAR}:{PLATFORM_JAR} "
            f"app_process /system/bin ScreenReader {DEVICE_XML}"
        )
        # -T: no terminal, so the bytes of the XML arrive unchanged.
        reader = cls(
            subprocess.Popen(
                ["adb", "shell", "-T", command],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        )
        try:
            if (line := reader._line(time.monotonic() + START_SECONDS)) != b"ready":
                raise ReaderError(f"the helper said {line[:100]!r} instead of ready")
        except ReaderError:
            reader.close()
            raise
        return reader

    def read(self) -> str | None:
        """The screen's XML, or None when it could not be read (never idle, no window)."""
        assert self._process.stdin is not None
        try:
            self._process.stdin.write(b"dump\n")
            self._process.stdin.flush()
        except OSError as error:
            raise ReaderError("the helper stopped") from error
        deadline = time.monotonic() + READ_SECONDS
        size = self._line(deadline)
        if not size.isdigit():
            raise ReaderError(f"the helper answered {size[:100]!r}")
        while len(self._buffer) < int(size):
            self._fill(deadline)
        body, self._buffer = self._buffer[: int(size)], self._buffer[int(size) :]
        return body.decode("utf-8") or None

    def _line(self, deadline: float) -> bytes:
        while b"\n" not in self._buffer:
            self._fill(deadline)
        line, _, self._buffer = self._buffer.partition(b"\n")
        return line

    def _fill(self, deadline: float) -> None:
        assert self._process.stdout is not None
        stream = self._process.stdout.fileno()
        ready, _, _ = select.select([stream], [], [], max(0.0, deadline - time.monotonic()))
        if not ready:
            raise ReaderError("the helper did not answer in time")
        chunk = os.read(stream, 65536)
        if not chunk:
            raise ReaderError("the helper stopped")
        self._buffer += chunk

    def close(self) -> None:
        """End the helper's input, which makes it disconnect; kill the adb call if it does not."""
        try:
            if self._process.stdin is not None:
                self._process.stdin.close()
            self._process.wait(timeout=10)
        except OSError, subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()
