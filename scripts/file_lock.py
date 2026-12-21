"""An exclusive lock on an open file, for macOS, Linux and Windows."""

import sys
from typing import IO, Any


def lock_file(file: IO[Any]) -> None:
    """Wait for the lock and hold it until the file is closed."""
    if sys.platform == "win32":
        import msvcrt

        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_LOCK, 1)
    else:
        import fcntl

        fcntl.flock(file, fcntl.LOCK_EX)
