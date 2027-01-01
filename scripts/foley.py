#!/usr/bin/env python3
"""Synthesize and verify subtle acoustic foley sounds for Petits Pas.

Uses only the Python standard library for deterministic PCM synthesis and
verification. OGG Vorbis encoding lazy-imports ``soundfile`` when available
or falls back to ``ffmpeg`` on PATH.
"""

from __future__ import annotations

import argparse
import array
import importlib
import math
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from collections.abc import Callable
from pathlib import Path
from typing import Any

SAMPLE_RATE = 44100
MAX_TOTAL_BYTES = 150 * 1024
OGG_MAGIC = b"OggS"

DEFAULT_OUT_DIR = Path(__file__).resolve().parents[1] / "app" / "src" / "main" / "res" / "raw"

FOLEY_NAMES: tuple[str, ...] = (
    "foley_tap",
    "foley_chime",
    "foley_page",
    "foley_complete",
)


def _cosine_fade_in(length: int, index: int) -> float:
    if length <= 0 or index >= length:
        return 1.0
    if index <= 0:
        return 0.0
    return 0.5 * (1.0 - math.cos(math.pi * index / length))


def _cosine_fade_out(total: int, length: int, index: int) -> float:
    if length <= 0 or index < total - length:
        return 1.0
    pos = index - (total - length)
    if pos >= length - 1:
        return 0.0
    return 0.5 * (1.0 + math.cos(math.pi * pos / (length - 1)))


def _normalize(samples: list[float], target_peak: float) -> list[float]:
    peak = max((abs(s) for s in samples), default=0.0)
    if peak == 0.0:
        return samples
    gain = target_peak / peak
    return [s * gain for s in samples]


def _clamp_fade(samples: list[float], fade_in_ms: float, fade_out_ms: float) -> list[float]:
    total = len(samples)
    in_len = max(1, int(SAMPLE_RATE * fade_in_ms / 1000.0))
    out_len = max(1, int(SAMPLE_RATE * fade_out_ms / 1000.0))
    return [
        s * _cosine_fade_in(in_len, i) * _cosine_fade_out(total, out_len, i)
        for i, s in enumerate(samples)
    ]


def _one_pole_lowpass(samples: list[float], cutoff_hz: float) -> list[float]:
    rc = 1.0 / (2.0 * math.pi * cutoff_hz)
    dt = 1.0 / SAMPLE_RATE
    alpha = dt / (rc + dt)
    out: list[float] = []
    prev = 0.0
    for s in samples:
        prev = prev + alpha * (s - prev)
        out.append(prev)
    return out


def _one_pole_highpass(samples: list[float], cutoff_hz: float) -> list[float]:
    rc = 1.0 / (2.0 * math.pi * cutoff_hz)
    dt = 1.0 / SAMPLE_RATE
    alpha = rc / (rc + dt)
    out: list[float] = []
    prev_out = 0.0
    prev_in = 0.0
    for s in samples:
        val = alpha * (prev_out + s - prev_in)
        prev_out = val
        prev_in = s
        out.append(val)
    return out


def _mallet_transient(rng: random.Random, duration_ms: float = 3.5) -> list[float]:
    count = max(1, int(SAMPLE_RATE * duration_ms / 1000.0))
    raw = [rng.uniform(-1.0, 1.0) for _ in range(count)]
    filtered = _one_pole_lowpass(_one_pole_highpass(raw, 400.0), 2200.0)
    env = [
        _cosine_fade_in(max(1, count // 6), i) * math.exp(-5.0 * i / count) for i in range(count)
    ]
    return _normalize([s * e for s, e in zip(filtered, env, strict=True)], 1.0)


def synthesize_tap() -> list[float]:
    """Soft wooden tap (~62 ms): damped woodblock resonance with gentle mallet attack."""
    duration_s = 0.062
    total = int(SAMPLE_RATE * duration_s)
    rng = random.Random(37200)
    transient = _mallet_transient(rng, duration_ms=3.2)

    samples: list[float] = []
    phase_main = 0.0
    phase_overtone = 0.0
    phase_body = 0.0
    for i in range(total):
        t = i / SAMPLE_RATE
        # Gentle downward pitch drop typical of a struck wooden block.
        freq = 305.0 + 35.0 * math.exp(-t / 0.008)
        phase_main += 2.0 * math.pi * freq / SAMPLE_RATE
        phase_overtone += 2.0 * math.pi * (freq * 2.74) / SAMPLE_RATE
        phase_body += 2.0 * math.pi * 175.0 / SAMPLE_RATE

        env_main = math.exp(-t / 0.017)
        env_overtone = math.exp(-t / 0.006)
        env_body = math.exp(-t / 0.011)

        val = (
            0.78 * env_main * math.sin(phase_main)
            + 0.24 * env_overtone * math.sin(phase_overtone)
            + 0.22 * env_body * math.sin(phase_body)
        )
        if i < len(transient):
            val += 0.14 * transient[i]
        samples.append(val)

    return _normalize(_clamp_fade(samples, fade_in_ms=1.5, fade_out_ms=5.0), 0.55)


def _marimba_note(freq_hz: float, length: int, rng: random.Random) -> list[float]:
    transient = _mallet_transient(rng, duration_ms=3.5)
    out: list[float] = []
    for i in range(length):
        t = i / SAMPLE_RATE
        env_1 = math.exp(-t / 0.105)
        env_2 = math.exp(-t / 0.060)
        env_4 = math.exp(-t / 0.022)
        val = (
            1.0 * env_1 * math.sin(2.0 * math.pi * freq_hz * t)
            + 0.14 * env_2 * math.sin(2.0 * math.pi * (freq_hz * 2.0) * t)
            + 0.11 * env_4 * math.sin(2.0 * math.pi * (freq_hz * 3.98) * t)
        )
        if i < len(transient):
            val += 0.07 * transient[i]
        out.append(val)
    return _clamp_fade(out, fade_in_ms=2.5, fade_out_ms=10.0)


def synthesize_chime() -> list[float]:
    """Gentle marimba perfect-fifth dyad (~310 ms): F4 then C5 staggered by 45 ms."""
    duration_s = 0.310
    total = int(SAMPLE_RATE * duration_s)
    stagger = int(SAMPLE_RATE * 0.045)
    rng = random.Random(37202)

    buf = [0.0] * total
    notes = (
        (0, 349.23, 0.85),  # F4
        (stagger, 523.25, 1.00),  # C5
    )
    for start, freq, gain in notes:
        note = _marimba_note(freq, total - start, rng)
        for j, sample in enumerate(note):
            buf[start + j] += gain * sample

    return _normalize(_clamp_fade(buf, fade_in_ms=2.0, fade_out_ms=14.0), 0.60)


def synthesize_page() -> list[float]:
    """Soft paper/page rustle (~140 ms): deterministic filtered noise with smooth envelope."""
    duration_s = 0.140
    total = int(SAMPLE_RATE * duration_s)
    rng = random.Random(37201)

    raw = [rng.uniform(-1.0, 1.0) for _ in range(total)]
    # Band-pass into an airy, tactile paper range without hiss or rumble.
    band = _one_pole_lowpass(_one_pole_highpass(raw, 1100.0), 4200.0)
    band = _one_pole_lowpass(band, 4800.0)

    samples: list[float] = []
    for i, s in enumerate(band):
        u = i / max(1, total - 1)
        hann = 0.5 * (1.0 - math.cos(2.0 * math.pi * u))
        # Subtle brush gesture: gentle rise, tiny dip, soft trailing whisper.
        gesture = 0.72 + 0.28 * math.sin(2.0 * math.pi * u)
        samples.append(s * (hann**1.15) * gesture)

    return _normalize(_clamp_fade(samples, fade_in_ms=4.0, fade_out_ms=8.0), 0.42)


def _bell_note(freq_hz: float, length: int) -> list[float]:
    out: list[float] = []
    for i in range(length):
        t = i / SAMPLE_RATE
        env_1 = math.exp(-t / 0.220)
        env_2 = math.exp(-t / 0.145)
        env_3 = math.exp(-t / 0.085)
        # Tiny acoustic shimmer between paired fundamentals.
        shimmer = 0.5 * (
            math.sin(2.0 * math.pi * (freq_hz - 0.9) * t)
            + math.sin(2.0 * math.pi * (freq_hz + 0.9) * t)
        )
        val = (
            0.85 * env_1 * shimmer
            + 0.22 * env_2 * math.sin(2.0 * math.pi * (freq_hz * 2.0) * t)
            + 0.09 * env_3 * math.sin(2.0 * math.pi * (freq_hz * 3.0) * t)
        )
        out.append(val)
    return _clamp_fade(out, fade_in_ms=4.0, fade_out_ms=35.0)


def synthesize_complete() -> list[float]:
    """Warm harmonic bell chord (~760 ms): soft arpeggiated C major triad + octave."""
    duration_s = 0.760
    total = int(SAMPLE_RATE * duration_s)
    buf = [0.0] * total
    notes = (
        (0.000, 523.25, 0.85),  # C5
        (0.075, 659.25, 0.90),  # E5
        (0.150, 783.99, 0.95),  # G5
        (0.225, 1046.50, 1.00),  # C6
    )
    for start_s, freq, gain in notes:
        start = int(SAMPLE_RATE * start_s)
        note = _bell_note(freq, total - start)
        for j, sample in enumerate(note):
            buf[start + j] += gain * sample

    return _normalize(_clamp_fade(buf, fade_in_ms=3.0, fade_out_ms=40.0), 0.65)


SYNTHESIZERS: dict[str, Callable[[], list[float]]] = {
    "foley_tap": synthesize_tap,
    "foley_chime": synthesize_chime,
    "foley_page": synthesize_page,
    "foley_complete": synthesize_complete,
}


def samples_to_pcm16(samples: list[float]) -> bytes:
    """Convert normalized float samples in [-1.0, 1.0] to 16-bit little-endian mono PCM."""
    pcm = array.array("h")
    for s in samples:
        clamped = max(-1.0, min(1.0, s))
        pcm.append(int(round(clamped * 32767.0)))
    if sys.byteorder != "little":
        pcm.byteswap()
    return pcm.tobytes()


def synthesize_pcm(name: str) -> bytes:
    """Return deterministic 16-bit mono PCM bytes for a named foley sound."""
    return samples_to_pcm16(SYNTHESIZERS[name]())


def _write_wav(path: Path, pcm16: bytes) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm16)


def _encode_ogg_with_soundfile(samples: list[float], out_path: Path) -> bool:
    try:
        soundfile: Any = importlib.import_module("soundfile")
    except ModuleNotFoundError:
        return False
    soundfile.write(str(out_path), samples, SAMPLE_RATE, format="OGG", subtype="VORBIS")
    return True


def _encode_ogg_with_ffmpeg(pcm16: bytes, out_path: Path) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        wav_path = Path(tmp) / f"{out_path.stem}.wav"
        _write_wav(wav_path, pcm16)
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(wav_path),
                "-c:a",
                "libvorbis",
                "-q:a",
                "3",
                str(out_path),
            ],
            check=True,
        )
    return True


def encode_ogg(samples: list[float], out_path: Path) -> None:
    """Encode float samples as an OGG Vorbis file using soundfile or ffmpeg."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if _encode_ogg_with_soundfile(samples, out_path):
        return
    if _encode_ogg_with_ffmpeg(samples_to_pcm16(samples), out_path):
        return
    raise RuntimeError(
        "Neither 'soundfile' nor 'ffmpeg' is available to encode OGG Vorbis files. "
        "Run: uv run --with soundfile python scripts/foley.py generate"
    )


def generate_all(out_dir: Path = DEFAULT_OUT_DIR) -> list[Path]:
    """Generate all 4 OGG Vorbis foley files into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name in FOLEY_NAMES:
        samples = SYNTHESIZERS[name]()
        out_path = out_dir / f"{name}.ogg"
        encode_ogg(samples, out_path)
        written.append(out_path)
    return written


def verify_dir(
    directory: Path = DEFAULT_OUT_DIR, max_total_bytes: int = MAX_TOTAL_BYTES
) -> list[str]:
    """Return a list of verification errors for the foley OGG files in directory."""
    errors: list[str] = []
    if not directory.is_dir():
        return [f"Missing directory: {directory}"]

    total_bytes = 0
    for name in FOLEY_NAMES:
        path = directory / f"{name}.ogg"
        if not path.is_file():
            errors.append(f"Missing file: {path.name}")
            continue
        data = path.read_bytes()
        if not data:
            errors.append(f"Empty file: {path.name}")
            continue
        if not data.startswith(OGG_MAGIC):
            errors.append(f"Invalid OGG header: {path.name}")
        total_bytes += len(data)

    if total_bytes >= max_total_bytes:
        errors.append(f"Total size {total_bytes} bytes is not strictly less than {max_total_bytes}")
    return errors


def _format_sizes(directory: Path) -> str:
    lines: list[str] = []
    total = 0
    for name in FOLEY_NAMES:
        path = directory / f"{name}.ogg"
        size = path.stat().st_size if path.is_file() else 0
        total += size
        lines.append(f"{path.name}: {size} bytes")
    lines.append(f"total: {total} bytes ({total / 1024.0:.2f} KB)")
    return "\n".join(lines)


def _unpack_pcm16(pcm16: bytes) -> list[int]:
    count = len(pcm16) // 2
    return list(struct.unpack(f"<{count}h", pcm16))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate and verify Petits Pas foley sounds.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    gen_parser = subparsers.add_parser("generate", help="Synthesize and encode foley OGG files.")
    gen_parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="Output directory.")

    ver_parser = subparsers.add_parser("verify", help="Verify generated foley OGG files.")
    ver_parser.add_argument(
        "--dir", type=Path, default=DEFAULT_OUT_DIR, help="Directory to verify."
    )

    args = parser.parse_args(argv)
    if args.command == "generate":
        generate_all(args.out)
        print(_format_sizes(args.out))
        return 0
    if args.command == "verify":
        errors = verify_dir(args.dir)
        if errors:
            for err in errors:
                print(err, file=sys.stderr)
            return 1
        print(_format_sizes(args.dir))
        print("OK")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
