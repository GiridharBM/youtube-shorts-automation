# YouTube Shorts automation

Two workflows generate Shorts using OpenCode only — no separate image, video, or TTS API, no Copilot, and no fallback providers.

- **Shorts factory (animated)** — one short per run. Scheduled ~36 times/day with the free `opencode-go/muse-ember-1.1-free` model and uploaded as unlisted; manual runs let you pick any model from the dropdown.
- **Generate faceless Shorts** — two skill-quality Shorts per run (one fact, one story), manual only. Uploads by default and always saves both MP4s and thumbnails as artifacts.

Both read the `OPENCODE_API_KEY` secret for OpenCode Go and the `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, and `YT_REFRESH_TOKEN` secrets for user-OAuth uploads. Scheduled model usage is $0; manual runs can select any listed OpenCode model.

Run the local helper tests with `npm test`. Rendering additionally requires FFmpeg, `rsvg-convert`, Piper, and the configured voice model.

If a run reports `invalid_grant` or `invalid_scope` during upload, the YouTube OAuth token needs to be re-minted with `youtube.force-ssl`. That one scope covers uploads, processing, and thumbnails for both workflows. Replace the `YT_REFRESH_TOKEN` secret under **Settings → Secrets and variables → Actions**. Do not put the token in source code or workflow logs.

## Manual faceless-shorts workflow

`.github/workflows/faceless-short.yml` is a separate workflow that generates **two** Shorts with the
vendored [`faceless-shorts`](.opencode/skills/faceless-shorts/SKILL.md) skill, using
OpenCode Go: one factual explainer and one story. It always saves both MP4s and thumbnails as a workflow
artifact and uploads them to YouTube by default. It runs 12 times/day (24 shorts/day) and can also be
triggered manually (set `upload_to_youtube` to `false` for a dry run).

`topic` defaults to `auto`: the fact short chooses its own subject, and the story short follows the
title it wrote. Type a topic instead to pin both videos to it. A run with one 3D style and one 2D style
takes roughly 1.5-2 hours on a hosted CPU runner; the 3D render is the slow part, not the model.
Manual runs can choose any model in the dropdown, including the free contributor models; scheduled Shorts
factory uses a free model, while scheduled faceless Shorts uses `opencode-go/glm-5.3-flash` because free
models have been unreliable on the long run.
See [`docs/faceless-shorts-ci.md`](docs/faceless-shorts-ci.md) for the Go credential, YouTube OAuth
setup, runner requirements, inputs, artifact locations, and both daily schedules.
