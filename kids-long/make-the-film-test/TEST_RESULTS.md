# make-the-film test (local only — not in any workflow)

Skill: `make-the-film` installed globally at `~/.agents/skills/make-the-film`.

## The film (two sentences)

A little yellow bus drives along a sunny garden road toward a tiny mouse sitting in
its path, so the mouse hops aside and waves. The bus brakes to a gentle stop beside
the mouse, its wheels easing still, and both face the audience happily as the music
resolves.

## How it was made

- Custom renderer written for this test: `render_film.py` (Pillow drawing, NumPy
  synthesized stereo score on the same clock, ffmpeg encode). No video-generation
  API, no workflow changes.
- Workprint/master: 960x540, 24 fps, 6.0 s, H.264 + AAC stereo.

## Loop notes

1. First frame within minutes: side-view bus/mouse scene at 960x540.
2. Biggest doubt: would the mouse's hop read, or would the bus hide it? First pass
   failed — the mouse was occluded behind the bus front at the hop and its head
   floated above its body (inspected decoded frames at 0.2s / 2.6s).
3. Workprint: full 6s timeline with synced melody, speed-tracking engine hum, hop
   sound, and final chord.
4. Look/name/change: moved the mouse to the foreground layer, lowered its head to
   meet the body, and filled the sky gap between the hills. Re-inspected the same
   timestamps: hop now reads in front of the bus, stop and wave read at the end.
5. Deliver checks (measured on the delivered `film.mp4`):
   - Decodes cleanly end to end; duration exactly 6.000s; 144 frames.
   - Audio: mean -19.1 dB, max -1.7 dB (headroom present).
   - Frames decoded from the final file were inspected at 0.2s, 2.6s, 3.1s, 5.8s.
   - Audio was measured, not heard — I cannot listen to the mix.

## Limits

- This is a flat 2D vector-style renderer, not true 3D. It proves the
  make-the-film loop and causal staging/sound sync cheaply; it does not by itself
  match Blender/three.js depth.
- Wheel rotation, braking ease-out, hop arc, and wave are all functions of the same
  timeline clock as the audio events.
