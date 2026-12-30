"""A quiet, original music bed plus a soft whoosh on each cut, made with numpy.

No samples and nothing to license. Four moods; the topic picks one, so a video
always sounds the same but the channel does not repeat one tune.
"""
from __future__ import annotations

import pathlib
import wave
import zlib

import numpy as np

SR = 48000
# root notes (Hz) of four bars, chord shape in semitones, beats per minute
MOODS = [
    ([110.00, 87.31, 130.81, 98.00], (0, 7, 12, 15), 76),   # wondering
    ([146.83, 116.54, 87.31, 130.81], (0, 7, 12, 16), 84),  # warm
    ([82.41, 98.00, 73.42, 110.00], (0, 7, 14, 15), 70),    # deep
    ([130.81, 98.00, 110.00, 87.31], (0, 7, 12, 19), 88),   # bright
]


def smooth(x: np.ndarray, hz: float) -> np.ndarray:
    """Cheap low-pass: fade out everything above `hz` in the spectrum."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) / (1 + (f / hz) ** 4), len(x))


def bed(total: float, topic: str) -> np.ndarray:
    roots, shape, bpm = MOODS[zlib.crc32(topic.encode()) % len(MOODS)]
    n = int(total * SR)
    out = np.zeros((n + 4 * SR, 2))
    beat = 60 / bpm
    bar = beat * 4
    for b in range(int(total / bar) + 1):
        root, at = roots[b % 4], int(b * bar * SR)
        t = np.arange(int((bar + 1.2) * SR)) / SR
        env = np.clip(np.minimum(t / 1.1, (bar + 1.2 - t) / 1.2), 0, 1)
        for k, semi in enumerate(shape):
            f = root * 2 ** (semi / 12)
            tone = sum(np.sin(2 * np.pi * f * h * (1 + d) * t) / h ** 2 for h in (1, 2, 3) for d in (-0.0015, 0.0015))
            pan = 0.5 + 0.35 * (-1) ** k
            seg = out[at:at + len(t)]
            seg += (tone * env * 0.09)[:len(seg), None] * [1 - pan, pan]
        for k in range(8):  # soft plucked notes, one every half beat
            f = 2 * root * 2 ** (shape[(k * 3 + b) % 4] / 12)
            t2 = np.arange(int(0.9 * SR)) / SR
            note = (np.sin(2 * np.pi * f * t2) + 0.3 * np.sin(4 * np.pi * f * t2)) * np.exp(-t2 * 5) * np.minimum(t2 / 0.006, 1)
            i = at + int(k * beat / 2 * SR)
            pan = 0.3 + 0.4 * (k % 2)
            seg = out[i:i + len(note)]
            seg += (note * 0.055)[:len(seg), None] * [1 - pan, pan]
    out = np.stack([smooth(out[:n, c], 2600) for c in (0, 1)], 1)
    fade = np.clip(np.minimum(np.arange(n) / SR / 0.8, (total - np.arange(n) / SR) / 1.4), 0, 1)
    return out * fade[:, None] / (np.abs(out).max() + 1e-9)


def write(path: pathlib.Path, total: float, topic: str, cuts: list[float]) -> None:
    mix = bed(total, topic) * 0.5
    rng = np.random.default_rng(5)
    w = int(0.42 * SR)
    shape = np.sin(np.pi * np.linspace(0, 1, w)) ** 2
    for i, at in enumerate(cuts):
        air = smooth(rng.standard_normal(w), 1500) * shape
        air *= 0.42 / (np.abs(air).max() + 1e-9)
        a = max(0, int((at - 0.2) * SR))
        seg = mix[a:a + w]
        side = 0.35 + 0.3 * (i % 2)
        seg += air[:len(seg), None] * [1 - side, side]
    with wave.open(str(path), "wb") as fh:
        fh.setnchannels(2), fh.setsampwidth(2), fh.setframerate(SR)
        fh.writeframes((np.clip(mix, -1, 1) * 32000).astype("<i2").tobytes())
