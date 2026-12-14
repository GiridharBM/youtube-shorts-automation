# YouTube Shorts automation

Two workflows generate Shorts using OpenCode only — no separate image, video, or TTS API, no Copilot, and no fallback providers.

- **Shorts factory (animated)** — one short per run. Scheduled 8 times/day with the free `opencode-go/muse-ember-1.1-free` model and uploaded as unlisted; manual runs let you pick any model from the dropdown.
- **Generate faceless Shorts** — two skill-quality Shorts per run (one fact, one story), manual only. Uploads by default and always saves both MP4s and thumbnails as artifacts.

Both read the `OPENCODE_API_KEY` secret for OpenCode Go and the `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, and `YT_REFRESH_TOKEN` secrets for user-OAuth uploads. Scheduled model usage is $0; manual runs can select any listed OpenCode model.

Run the local helper tests with `npm test`. Rendering additionally requires FFmpeg, `rsvg-convert`, Piper, and the configured voice model.

If a run reports `invalid_grant` or `invalid_scope` during upload, the YouTube OAuth token needs to be re-minted with `youtube.force-ssl`. That one scope covers uploads, processing, and thumbnails for both workflows. Replace the `YT_REFRESH_TOKEN` secret under **Settings → Secrets and variables → Actions**. Do not put the token in source code or workflow logs.

## Manual faceless-shorts workflow

`.github/workflows/faceless-short.yml` is a separate workflow that generates **two** Shorts with the
vendored [`faceless-shorts`](.opencode/skills/faceless-shorts/SKILL.md) skill, using
OpenCode Go: one factual explainer and one story. It always saves both MP4s and thumbnails as a workflow
artifact and uploads them to YouTube by default. It runs 8 times/day (16 shorts/day) and can also be
triggered manually (set `upload_to_youtube` to `false` for a dry run).

`topic` defaults to `auto`: the fact short chooses its own subject, and the story short follows the
title it wrote. Type a topic instead to pin both videos to it. A run with one 3D style and one 2D style
takes roughly 1.5-2 hours on a hosted CPU runner; the 3D render is the slow part, not the model.
Manual runs can choose any model in the dropdown, including the free contributor models; all scheduled
and chained runs use the free `opencode-go/muse-ember-1.1-free` model.
See [`docs/faceless-shorts-ci.md`](docs/faceless-shorts-ci.md) for the Go credential, YouTube OAuth
setup, runner requirements, inputs, artifact locations, and both daily schedules.

## Kids long animation workflow

`.github/workflows/kids-long-video.yml` is a separate workflow for original 10-15 minute children's
animations. It runs once daily at 04:00 UTC and can also be triggered manually with `topic`, `length`
(10/12/15), a free model, voice, and visibility. It builds an isolated runtime from `shorts-factory/`,
writes a storyboard with original characters (public-domain rhymes only), renders 2D at 24 fps, and
uploads with `selfDeclaredMadeForKids: true`. It does not touch the Shorts workflows.
Runtime is roughly 1-3 hours per video, so expect one long video per day.
