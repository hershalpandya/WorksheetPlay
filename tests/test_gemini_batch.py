"""Tests for the stateful Gemini Batch job runner (submit_job / collect_job)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gemini_batch  # noqa: E402
from jsonio import DataError  # noqa: E402


class GeminiBatchJobTest(unittest.TestCase):
    def test_submit_creates_state_atomically_and_saves_job(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "batch.json"
            with (
                mock.patch.object(gemini_batch, "upload", return_value="files/123") as upload,
                mock.patch.object(gemini_batch, "submit", return_value="batches/456") as submit,
            ):
                state = gemini_batch.submit_job(
                    state_path,
                    key="k",
                    model="m",
                    display_prefix="appforkids-test",
                    rows=iter([{"key": "a"}]),
                    metadata={"items": {"a": 1}},
                    collect_hint="use collect",
                )
            upload.assert_called_once()
            submit.assert_called_once()
            self.assertEqual(state["job"], "batches/456")
            saved = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["job"], "batches/456")
            self.assertEqual(saved["items"], {"a": 1})

            with self.assertRaisesRegex(DataError, "use collect"):
                gemini_batch.submit_job(
                    state_path,
                    key="k",
                    model="m",
                    display_prefix="appforkids-test",
                    rows=iter([]),
                    metadata={},
                    collect_hint="use collect",
                )

    def test_submit_rolls_back_state_file_on_upload_failure(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "batch.json"
            with (
                mock.patch.object(gemini_batch, "upload", side_effect=DataError("boom")),
                self.assertRaisesRegex(DataError, "boom"),
            ):
                gemini_batch.submit_job(
                    state_path,
                    key="k",
                    model="m",
                    display_prefix="appforkids-test",
                    rows=iter([]),
                    metadata={},
                    collect_hint="use collect",
                )
            self.assertFalse(state_path.exists())

    def test_collect_handles_recovery_mismatch_pending_error_and_rows(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "batch.json"
            state_path.write_text(
                json.dumps({"display": "d-1", "model": "m", "keys": ["a"]}), encoding="utf-8"
            )
            with self.assertRaisesRegex(DataError, "--job"):
                gemini_batch.collect_job(
                    state_path, key="k", required_fields={"keys"}, label="test batch"
                )

            with (
                mock.patch.object(
                    gemini_batch, "status", return_value={"metadata": {"displayName": "other"}}
                ),
                self.assertRaisesRegex(DataError, "display name"),
            ):
                gemini_batch.collect_job(
                    state_path,
                    key="k",
                    required_fields={"keys"},
                    label="test batch",
                    job="batches/1",
                )

            with mock.patch.object(
                gemini_batch,
                "status",
                return_value={
                    "metadata": {"displayName": "d-1", "state": "RUNNING"},
                    "done": False,
                },
            ):
                self.assertIsNone(
                    gemini_batch.collect_job(
                        state_path,
                        key="k",
                        required_fields={"keys"},
                        label="test batch",
                        job="batches/1",
                    )
                )
            self.assertEqual(json.loads(state_path.read_text(encoding="utf-8"))["job"], "batches/1")

            with self.assertRaisesRegex(DataError, "--job"):
                gemini_batch.collect_job(
                    state_path,
                    key="k",
                    required_fields={"keys"},
                    label="test batch",
                    job="batches/2",
                )

            with (
                mock.patch.object(
                    gemini_batch,
                    "status",
                    return_value={
                        "metadata": {"displayName": "d-1"},
                        "done": True,
                        "error": {"message": "failed hard"},
                    },
                ),
                self.assertRaisesRegex(DataError, "failed hard"),
            ):
                gemini_batch.collect_job(
                    state_path, key="k", required_fields={"keys"}, label="test batch"
                )

            with (
                mock.patch.object(
                    gemini_batch,
                    "status",
                    return_value={"metadata": {"displayName": "d-1"}, "done": True},
                ),
                mock.patch.object(
                    gemini_batch,
                    "results",
                    return_value=iter([{"key": "a", "ok": True}, {"key": "b", "error": "bad"}]),
                ),
            ):
                collected = gemini_batch.collect_job(
                    state_path, key="k", required_fields={"keys"}, label="test batch"
                )
                self.assertIsNotNone(collected)
                assert collected is not None
                self.assertEqual(list(collected.rows), [{"key": "a", "ok": True}])


if __name__ == "__main__":
    unittest.main()
