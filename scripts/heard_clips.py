"""What speech-to-text heard in each read-aloud clip, kept so no recording is paid for twice.

Each app commits `app/src/<flavor>/heard-clips.json`: for each kind of hearing, clip key -> the
latest answer, with the SHA-256 of the recording it heard and the time. An answer serves only that
exact recording, so a re-recorded clip is heard again and an unchanged one never is (#285).
"""

import json
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from file_lock import lock_file
from jsonio import DataError, read_json

FILE_NAME = "heard-clips.json"
# The unhinted hearing of `language-check`, and the one in the app's language of `transcribe`.
LANGUAGE_CHECK = "languageCheck"
TRANSCRIBE = "transcribe"
KINDS = (LANGUAGE_CHECK, TRANSCRIBE)
REQUIRED = {
    LANGUAGE_CHECK: ("sha256", "transcript", "language", "date"),
    TRANSCRIBE: ("sha256", "text", "date"),
}


class HeardClips:
    """One app's saved hearings."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self, kind: str) -> dict[str, dict[str, Any]]:
        return self._read()[kind]

    def save(self, kind: str, records: Mapping[str, dict[str, Any]]) -> None:
        """Add the records, replacing earlier hearings of the same clips."""
        if not records:
            return
        with self._locked():
            data = self._read()
            data[kind].update(records)
            self._write(data)

    def _write(self, data: dict[str, dict[str, dict[str, Any]]]) -> None:
        temporary = self.path.with_suffix(".tmp")
        temporary.write_bytes(_one_line_per_clip(data).encode("utf-8"))
        temporary.replace(self.path)

    def prune(self, recordings: Mapping[str, str]) -> int:
        """Keep only hearings of these clip key -> SHA-256 recordings; returns how many went."""
        with self._locked():
            data = self._read()
            kept = {
                kind: {
                    key: record
                    for key, record in records.items()
                    if recordings.get(key) == record["sha256"]
                }
                for kind, records in data.items()
            }
            dropped = sum(len(data[kind]) - len(kept[kind]) for kind in KINDS)
            if dropped:
                self._write(kept)
        return dropped

    def _read(self) -> dict[str, dict[str, dict[str, Any]]]:
        data = read_json(self.path) if self.path.exists() else {}
        if not isinstance(data, dict) or not set(data) <= set(KINDS):
            raise DataError(f"{self.path}: expected {', '.join(KINDS)}")
        for kind, records in data.items():
            if not isinstance(records, dict) or not all(
                isinstance(record, dict)
                and all(isinstance(record.get(name), str) for name in REQUIRED[kind])
                for record in records.values()
            ):
                raise DataError(f"{self.path}: {kind}: each clip needs {', '.join(REQUIRED[kind])}")
        return {kind: data.get(kind, {}) for kind in KINDS}

    @contextmanager
    def _locked(self) -> Iterator[None]:
        """Keep two runs for one app from dropping each other's answers."""
        with self.path.with_suffix(".lock").open("a+") as lock:
            lock_file(lock)
            yield


def _one_line_per_clip(data: dict[str, dict[str, dict[str, Any]]]) -> str:
    """JSON whose diff shows one line for each clip heard."""
    sections = []
    for kind in KINDS:
        lines = [
            f"    {json.dumps(key)}: {json.dumps(record, ensure_ascii=False, sort_keys=True)}"
            for key, record in sorted(data[kind].items())
        ]
        body = "{\n" + ",\n".join(lines) + "\n  }" if lines else "{}"
        sections.append(f"  {json.dumps(kind)}: {body}")
    return "{\n" + ",\n".join(sections) + "\n}\n"
