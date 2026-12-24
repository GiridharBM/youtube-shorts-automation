# Kids long animation workflow

`.github/workflows/kids-long-video.yml` produces original 10-15 minute animated videos for children.
It is separate from the Shorts workflows and does not modify them.

## Schedule and inputs

- Runs once daily at **04:00 UTC / 09:30 IST**, or manually via **Run workflow**.
- `topic`: `auto` or a specific topic.
- `length`: any value from **1 to 15 minutes** (default 12). The storyboard scales to about 11.5 beats and
  138 narration words per minute (about 12 words per beat, matching Piper pace); values outside the range
  fail before generation.
- `style`: one of `inside-out`, `stick-story`, `tall-tale`, `paper-atlas`, `deep-dive`, `night-file`
  (default `inside-out`). The style guides the storyboard prompt and maps to a colour palette:
  `mint`, `ember`, `amber`, `ultra`, or `midnight`.
- `model`: a free OpenCode model only (default `opencode/deepseek-v4.1-flash-free`).
- `voice`: Piper English voice (default `piper:en_US-amy-medium`).
- `upload_to_youtube`: true by default; set false for a dry run.
- `youtube_visibility`: unlisted by default; private or public also allowed.
- `render_3d`: false by default (flat 2D). Set true for the **2.5D three.js path**: original low-poly
  bus/animal characters, flat bright colours, simple camera moves, 12 fps, rendered in 120-second chunks
  and concatenated with ffmpeg. No external video API is used; three.js is vendored under `web3d/vendor`.
- Character models are built with **Sculta** (local Rust/WASM modeler, MCP + CLI): sources live in
  `kids-long/models/*.sculta` (Z-up coordinates) and the exported GLBs in `kids-long/web3d/models/`.
  Regenerate with `npx sculta-3d eval --strict --out kids-long/web3d/models/mouse.glb --render preview.png kids-long/models/mouse.sculta`.
  Sculta only models static geometry; animation/camera/muxing stay in three.js + ffmpeg.
  The 2.5D renderer now uses the Shorts skill's own `core/engine.js` (copied to `kids-long/web3d/engine.js`):
  Neutral tone mapping, soft 1024 shadows, and RoomEnvironment light, with bloom/DOF disabled and
  environment intensity lowered to 0.35 so colours stay saturated. Shorts workflows are untouched.

Colab is **not** the production path (no unattended scheduling, idle disconnects). For a quality
comparison only, `kids-long/colab/blender_kids_prototype.ipynb` renders the same bus/mouse scene with
Blender Cycles on a Colab GPU (Runtime → T4 GPU → Run all → download `kids_prototype.mp4`).

## How it works

1. Copies `shorts-factory/` into an isolated `$RUNNER_TEMP/kids-long` runtime so the Shorts pipeline is untouched.
2. Overwrites its config with `kids-long/config.yaml`: 80 beats, ~1000 words, 24 fps, **1920x1080 landscape**, gentle kids tone. The 2.5D path renders at 960x540 internally and upscales to the 1920x1080 master with a safe area so characters stay inside the frame.
3. `kids-long/write_script.mjs` asks a free OpenCode model for a strict JSON storyboard, retries and rotates free models on transient errors, and writes `build/script.json`.
4. Reuses `tts.py`, `words.py`, `stage.py`, and `capture.mjs` from the runtime to render the 2D animation.
5. `render.py` muxes narration. `kids-long/upload.py` uploads with `selfDeclaredMadeForKids: true`.
6. The MP4, storyboard, contact sheet, and upload report are saved as an artifact for 14 days.

## Content rules

Use original characters and settings. Public-domain nursery rhymes are allowed. Do not copy modern TV
shows, brands, characters, or copyrighted songs. No scary themes, violence, product placement, or branding.
The upload is declared made-for-kids, so comments and personalized ads are disabled by YouTube.

## Limits

A 12-minute 2D render takes roughly 1-3 hours on a hosted CPU runner, so the job timeout is 360 minutes
and the cron is one run per day. The channel's own upload limit still applies. Free models can hit usage
limits; the script step retries and rotates free models, but a hard limit can still fail the run.
