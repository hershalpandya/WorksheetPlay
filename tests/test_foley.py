"""Unit tests for scripts/foley.py."""

from __future__ import annotations

import importlib
import io
import shutil
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import foley  # noqa: E402


class FoleySynthesisTests(unittest.TestCase):
    def test_deterministic_pcm(self) -> None:
        for name in foley.FOLEY_NAMES:
            with self.subTest(sound=name):
                first = foley.synthesize_pcm(name)
                second = foley.synthesize_pcm(name)
                self.assertEqual(first, second)
                self.assertGreater(len(first), 0)
                self.assertEqual(len(first) % 2, 0)

    def test_duration_bounds(self) -> None:
        expected_ms = {
            "foley_tap": (55.0, 70.0),
            "foley_chime": (280.0, 340.0),
            "foley_page": (120.0, 160.0),
            "foley_complete": (650.0, 850.0),
        }
        for name, (low_ms, high_ms) in expected_ms.items():
            with self.subTest(sound=name):
                samples = foley.SYNTHESIZERS[name]()
                duration_ms = len(samples) * 1000.0 / foley.SAMPLE_RATE
                self.assertGreaterEqual(duration_ms, low_ms)
                self.assertLessEqual(duration_ms, high_ms)

    def test_amplitude_and_smooth_edges(self) -> None:
        for name in foley.FOLEY_NAMES:
            with self.subTest(sound=name):
                samples = foley.SYNTHESIZERS[name]()
                peak = max(abs(s) for s in samples)
                self.assertGreater(peak, 0.2)
                self.assertLessEqual(peak, 0.95)
                # No hard DC click at start or end.
                self.assertLess(abs(samples[0]), 0.01)
                self.assertLess(abs(samples[-1]), 0.01)

    def test_pcm16_roundtrip_and_clamping(self) -> None:
        pcm = foley.samples_to_pcm16([-1.5, -0.5, 0.0, 0.5, 1.5])
        unpacked = list(struct.unpack(f"<{len(pcm) // 2}h", pcm))
        self.assertEqual(unpacked[0], -32767)
        self.assertEqual(unpacked[2], 0)
        self.assertEqual(unpacked[4], 32767)
        self.assertAlmostEqual(unpacked[1], -16384, delta=1)
        self.assertAlmostEqual(unpacked[3], 16384, delta=1)


class FoleyAssetsAndVerifyTests(unittest.TestCase):
    def test_committed_ogg_assets_valid(self) -> None:
        self.assertTrue(foley.DEFAULT_OUT_DIR.is_dir())
        total = 0
        for name in foley.FOLEY_NAMES:
            path = foley.DEFAULT_OUT_DIR / f"{name}.ogg"
            with self.subTest(file=path.name):
                self.assertTrue(path.is_file())
                data = path.read_bytes()
                self.assertGreater(len(data), 0)
                self.assertTrue(data.startswith(b"OggS"))
                total += len(data)
        self.assertLess(total, foley.MAX_TOTAL_BYTES)

    def test_verify_cli_success_on_default_dir(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = foley.main(["verify", "--dir", str(foley.DEFAULT_OUT_DIR)])
        self.assertEqual(code, 0)
        self.assertIn("OK", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")

    def test_verify_cli_missing_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = foley.main(["verify", "--dir", str(missing)])
            self.assertEqual(code, 1)
            self.assertIn("Missing directory", stderr.getvalue())

    def test_verify_cli_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            for name in foley.FOLEY_NAMES[:-1]:
                (target / f"{name}.ogg").write_bytes(b"OggS" + b"\x00" * 16)
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = foley.main(["verify", "--dir", str(target)])
            self.assertEqual(code, 1)
            self.assertIn("Missing file: foley_complete.ogg", stderr.getvalue())

    def test_verify_cli_empty_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            for name in foley.FOLEY_NAMES:
                (target / f"{name}.ogg").write_bytes(b"OggS" + b"\x00" * 16)
            (target / "foley_page.ogg").write_bytes(b"")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = foley.main(["verify", "--dir", str(target)])
            self.assertEqual(code, 1)
            self.assertIn("Empty file: foley_page.ogg", stderr.getvalue())

    def test_verify_cli_bad_header(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            for name in foley.FOLEY_NAMES:
                (target / f"{name}.ogg").write_bytes(b"OggS" + b"\x00" * 16)
            (target / "foley_tap.ogg").write_bytes(b"RIFF" + b"\x00" * 16)
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = foley.main(["verify", "--dir", str(target)])
            self.assertEqual(code, 1)
            self.assertIn("Invalid OGG header: foley_tap.ogg", stderr.getvalue())

    def test_verify_cli_over_size_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            # Exactly MAX_TOTAL_BYTES - 1 must pass; exact MAX_TOTAL_BYTES must fail.
            per_file = foley.MAX_TOTAL_BYTES // len(foley.FOLEY_NAMES)
            for idx, name in enumerate(foley.FOLEY_NAMES):
                size = per_file - (1 if idx == 0 else 0)
                (target / f"{name}.ogg").write_bytes(b"OggS" + b"\x00" * (size - 4))
            stdout = io.StringIO()
            stderr = io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = foley.main(["verify", "--dir", str(target)])
            self.assertEqual(code, 0)

            (target / f"{foley.FOLEY_NAMES[0]}.ogg").write_bytes(b"OggS" + b"\x00" * (per_file - 4))
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = foley.main(["verify", "--dir", str(target)])
            self.assertEqual(code, 1)
            self.assertIn("not strictly less than", stderr.getvalue())

    def test_encode_ogg_errors_when_no_encoder_available(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(
                importlib, "import_module", side_effect=ModuleNotFoundError("soundfile")
            ),
            mock.patch.object(shutil, "which", return_value=None),
            self.assertRaises(RuntimeError),
        ):
            foley.encode_ogg([0.0, 0.1, 0.0], Path(tmp) / "out.ogg")

    def test_generate_cli_uses_encoder(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(
                foley,
                "encode_ogg",
                side_effect=lambda _samples, out_path: out_path.write_bytes(b"OggS" + b"\x00" * 8),
            ) as enc,
        ):
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = foley.main(["generate", "--out", tmp])
            self.assertEqual(code, 0)
            self.assertEqual(enc.call_count, 4)
            self.assertIn("total:", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
