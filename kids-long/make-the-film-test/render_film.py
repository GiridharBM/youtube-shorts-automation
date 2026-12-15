#!/usr/bin/env python3
"""make-the-film test: custom Pillow renderer + NumPy synth audio, encoded with ffmpeg.

Film in two sentences: a little yellow bus drives along a sunny garden road toward a
tiny mouse sitting in its path, so the mouse hops aside and waves. The bus brakes to a
gentle stop beside the mouse, its wheels easing still, and both face the audience
happily as the music resolves.
"""
import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
FRAMES = ROOT / "frames"
W, H, FPS, DUR = 960, 540, 24, 6.0
N = int(FPS * DUR)
BUS_X0, BUS_TRAVEL, BUS_STOP_T = 110, 310, 3.2
MOUSE_X0, MOUSE_X1, HOP_T0, HOP_T1 = 700, 790, 2.2, 3.0
ROAD_Y = 430


def bus_state(t):
    if t >= BUS_STOP_T:
        return BUS_X0 + BUS_TRAVEL, 0.0
    u = t / BUS_STOP_T
    dist = BUS_TRAVEL * (1 - (1 - u) ** 3)
    speed = BUS_TRAVEL * 3 * (1 - u) ** 2 / BUS_STOP_T
    return BUS_X0 + dist, speed


def mouse_state(t):
    if t < HOP_T0:
        return MOUSE_X0, 0.0, math.sin(t * 2.0) * 2.0
    if t < HOP_T1:
        u = (t - HOP_T0) / (HOP_T1 - HOP_T0)
        return MOUSE_X0 + (MOUSE_X1 - MOUSE_X0) * u, -math.sin(math.pi * u) * 70, 0.0
    return MOUSE_X1, 0.0, math.sin(t * 3.0) * 3.0


def draw_frame(t):
    img = Image.new("RGB", (W, H), (150, 210, 250))
    d = ImageDraw.Draw(img)
    # sky bands + sun + clouds
    for i in range(8):
        shade = int(150 + i * 6)
        d.rectangle([0, i * 34, W, (i + 1) * 34], fill=(shade - 30, 200, 245))
    d.ellipse([790, 30, 870, 110], fill=(255, 220, 80), outline=(240, 180, 40), width=3)
    for cx, cy, s in [(150, 70, 1), (480, 110, 0.8), (700, 50, 1.2)]:
        x = (cx - int(t * 8)) % (W + 220) - 110
        d.ellipse([x, cy, x + 130 * s, cy + 42 * s], fill="white")
        d.ellipse([x + 30 * s, cy - 18 * s, x + 95 * s, cy + 30 * s], fill="white")

    bus_x, speed = bus_state(t)
    dist = bus_x - BUS_X0
    parallax = dist * 0.45
    # hills + trees (parallax)
    d.rectangle([0, 252, W, ROAD_Y], fill=(125, 198, 108))
    d.ellipse([-220, 250, 420, 470], fill=(130, 200, 110))
    d.ellipse([430, 270, 1080, 480], fill=(120, 195, 105))
    for wx in (60, 380, 760):
        x = wx - int(parallax) % 1100
        if x < -60:
            x += 1100
        d.rectangle([x + 14, 300, x + 26, 380], fill=(130, 85, 40))
        d.ellipse([x - 18, 230, x + 58, 330], fill=(70, 165, 80))
    # road + dashes
    d.rectangle([0, ROAD_Y, W, H], fill=(105, 105, 115))
    dash_off = int(dist) % 90
    for x in range(-90 + dash_off, W, 90):
        d.rectangle([x, ROAD_Y + 46, x + 48, ROAD_Y + 56], fill=(255, 220, 80))

    # shadows
    d.ellipse([bus_x + 10, ROAD_Y + 52, bus_x + 330, ROAD_Y + 78], fill=(80, 85, 90))
    mx, my, _ = mouse_state(t)
    hop_h = -my
    sh_w = max(18, 52 - hop_h * 0.35)
    d.ellipse([mx - sh_w, ROAD_Y + 58, mx + sh_w, ROAD_Y + 76], fill=(85, 110, 80))

    def draw_mouse():
        body_cx, body_cy = mx, ROAD_Y + 18 + my
        d.arc([body_cx - 62, body_cy - 8, body_cx - 6, body_cy + 52], 200, 330, fill=(170, 130, 130), width=5)
        d.ellipse([body_cx - 30, body_cy - 8, body_cx + 30, body_cy + 52], fill=(195, 155, 155), outline=(150, 110, 110), width=2)
        hx, hy = body_cx, body_cy - 24
        d.ellipse([hx - 26, hy - 48, hx - 2, hy - 24], fill=(205, 165, 165), outline=(150, 110, 110), width=2)
        d.ellipse([hx + 2, hy - 48, hx + 26, hy - 24], fill=(205, 165, 165), outline=(150, 110, 110), width=2)
        d.ellipse([hx - 24, hy - 34, hx + 24, hy + 22], fill=(205, 165, 165), outline=(150, 110, 110), width=2)
        d.ellipse([hx - 13, hy - 12, hx - 5, hy - 4], fill=(30, 30, 30))
        d.ellipse([hx + 5, hy - 12, hx + 13, hy - 4], fill=(30, 30, 30))
        d.ellipse([hx - 4, hy + 2, hx + 4, hy + 10], fill=(220, 100, 110))
        # waving arm after the hop lands
        if t >= HOP_T1:
            ang = math.radians(-50 + math.sin(t * 6.0) * 22)
            ax, ay = hx + 20, hy + 4
            d.line([ax, ay, ax + math.cos(ang) * 34, ay - math.sin(ang) * 34], fill=(195, 155, 155), width=7)
        d.ellipse([body_cx - 26, body_cy + 46, body_cx - 6, body_cy + 56], fill=(170, 130, 130))
        d.ellipse([body_cx + 6, body_cy + 46, body_cx + 26, body_cy + 56], fill=(170, 130, 130))

    # ---- bus ----
    by = ROAD_Y - 118 + int(math.sin(t * 9.0) * (1.5 if speed < 1 else 0.6))
    d.rounded_rectangle([bus_x, by, bus_x + 340, by + 118], radius=18, fill=(248, 182, 20), outline=(200, 130, 10), width=3)
    d.rounded_rectangle([bus_x - 4, by - 18, bus_x + 344, by + 6], radius=9, fill=(225, 70, 55))
    for i in range(4):
        wx = bus_x + 28 + i * 78
        d.rounded_rectangle([wx, by + 22, wx + 56, by + 66], radius=8, fill=(175, 225, 250), outline=(120, 160, 190), width=2)
    d.ellipse([bus_x + 318, by + 58, bus_x + 338, by + 78], fill=(255, 240, 170), outline=(200, 160, 40), width=2)
    d.rounded_rectangle([bus_x - 8, by + 88, bus_x + 348, by + 104], radius=6, fill=(200, 130, 10))
    wheel_angle = dist / 26.0
    for wx in (bus_x + 70, bus_x + 262):
        cy = by + 118
        d.ellipse([wx - 27, cy - 27, wx + 27, cy + 27], fill=(45, 52, 62))
        d.ellipse([wx - 11, cy - 11, wx + 11, cy + 11], fill=(210, 215, 220))
        for k in range(3):
            a = wheel_angle + k * 2 * math.pi / 3
            d.line([wx, cy, wx + math.cos(a) * 22, cy + math.sin(a) * 22], fill=(210, 215, 220), width=4)
    draw_mouse()
    return img


def synth_audio():
    sr, n = 44100, int(DUR * 44100)
    t = np.arange(n) / sr
    audio = np.zeros(n)
    # cheerful melody, 8th-note arpeggio
    notes = [523.25, 659.25, 783.99, 659.25, 880.0, 783.99, 659.25, 783.99]
    for i, f in enumerate(notes * 2):
        start = int(i * 0.375 * sr)
        seg = int(0.34 * sr)
        env = np.exp(-np.linspace(0, 5, seg))
        tt = np.arange(seg) / sr
        audio[start:start + seg] += (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * env * 0.10
    # soft final chord
    start = int(4.2 * sr)
    seg = n - start
    tt = np.arange(seg) / sr
    chord = sum(np.sin(2 * np.pi * f * tt) for f in (523.25, 659.25, 783.99)) / 3
    audio[start:] += chord * np.exp(-tt * 0.8) * 0.08
    # engine hum follows bus speed, easing out as it brakes
    speed = np.array([bus_state(min(float(x), DUR))[1] for x in (t[::441] )])
    speed_full = np.interp(t, np.arange(len(speed)) * 0.01, speed)
    freq = 55 + speed_full * 0.25
    phase = np.cumsum(freq) / sr
    engine = (np.sin(2 * np.pi * phase) + 0.5 * np.sin(4 * np.pi * phase) + 0.33 * np.sin(6 * np.pi * phase)) / 1.83
    audio += engine * np.clip(speed_full / 300.0, 0, 1) * 0.05
    # hop boing
    start = int(HOP_T0 * sr)
    seg = int(0.35 * sr)
    tt = np.arange(seg) / sr
    sweep = 250 + 500 * (tt / 0.35)
    audio[start:start + seg] += np.sin(2 * np.pi * np.cumsum(sweep) / sr) * np.exp(-tt * 9) * 0.16
    peak = np.max(np.abs(audio)) or 1.0
    audio = audio / peak * 0.82
    stereo = np.column_stack([audio, audio])
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(str(ROOT / "score.wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return peak


def main():
    FRAMES.mkdir(parents=True, exist_ok=True)
    for old in FRAMES.glob("f*.png"):
        old.unlink()
    for i in range(N):
        draw_frame(i / FPS).save(FRAMES / f"f{i:03d}.png")
    frames_peak = synth_audio()
    print(f"frames={N} audio_raw_peak={frames_peak:.3f}")
    out = ROOT / "film.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", str(FRAMES / "f%03d.png"),
        "-i", str(ROOT / "score.wav"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", str(out),
    ], check=True)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
