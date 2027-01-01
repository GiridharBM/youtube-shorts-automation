# YouTube Shorts automation

**Shorts chain** (`shorts-chain.yml`) begins the day; each video run then starts the next one until the daily limit. Two workflows generate Shorts for free: OpenCode writes them, a local voice reads them, and Cloudflare's free plan paints the pictures.

- **Shorts factory (animated)** — one short per run. Started by the chain with the free `opencode/deepseek-v4.1-flash-free` model and uploaded as public; manual runs let you pick any model from the dropdown.
- **Generate faceless Shorts** — two skill-quality Shorts per run (one fact, one story), manual only. Uploads by default and always saves both MP4s and thumbnails as artifacts.

Every video stays in one niche: **"What if you were trapped?"**, survival in one specific dangerous place.

Both read the `OPENCODE_API_KEY` secret for OpenCode Go and the `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, and `YT_REFRESH_TOKEN` secrets for user-OAuth uploads. Scheduled model usage is $0; manual runs can select any listed OpenCode model.

## Free pictures (Cloudflare Workers AI)

Without this setup both workflows still run, with drawn scenes instead of painted pictures.

1. Create a free Cloudflare account and stay on the **Workers Free** plan. It allows about 95 pictures a day and
   refuses further requests instead of billing.
2. In the dashboard, copy the **Account ID**, then create an API token with the **Workers AI: Read** and **Workers AI: Edit** permissions.
3. Add both under **Settings → Secrets and variables → Actions** as `CF_ACCOUNT_ID` and `CF_API_TOKEN`.

The limit is 6 videos a day (`DAILY_VIDEOS` repository variable, at most 12), which needs about 66 of the roughly 95
pictures the free plan covers: 13 for each Shorts factory
run and 20 for each Faceless Shorts run. If many extra
manual runs use up the allowance, automatic runs wait until it is
back, and publish nothing meanwhile. In practice that is around midday UTC, not 00:00 UTC as documented.

### Motion

Each picture becomes a small 3D scene: `tools/depth.py` measures how near everything is, and `src/core/depth.js` moves the camera
through it, with moving water, rocking boats, fog, flickering light and weather behind the subject. Both files live in
`.opencode/skills/faceless-shorts/styles/painted-story/example/` and serve both workflows.

### Checks and covers

`tools/check.py` counts arms and hands in every picture with a free model; wrong ones are painted again, twice at most.
`tools/thumb.py` makes the thumbnail: the opening picture with two or three huge words. Both sit next to `depth.py`.

### Picture styles

Both **Run workflow** forms have a style menu (`style` in Shorts factory, `look` in Faceless Shorts):

| Style | Look |
|---|---|
| `anime-film` | Hand-painted anime film with bold colour. The daily schedule uses this |
| `bunker-thriller` | Teal concrete, warm lamplight and one red light, like Orrin Island |
| `storybook` | Dark fairytale in gouache and ink |
| `retro-comic` | 1970s adventure comic |
| `clay-diorama` | Stop-motion clay and miniature sets |

To change a style or add one, edit `.opencode/skills/faceless-shorts/styles/painted-story/example/tools/looks.json`, then
add its name to the menus in both workflow files.

Run the local helper tests with `npm test`. Rendering additionally requires FFmpeg, `rsvg-convert`, Piper, and the configured voice model.

If a run reports `invalid_grant` or `invalid_scope` during upload, the YouTube OAuth token needs to be re-minted with `youtube.force-ssl`. That one scope covers uploads, processing, and thumbnails for both workflows. Replace the `YT_REFRESH_TOKEN` secret under **Settings → Secrets and variables → Actions**. Do not put the token in source code or workflow logs.

## Manual faceless-shorts workflow

`.github/workflows/faceless-short.yml` is a separate workflow that generates **two** Shorts with the
vendored [`faceless-shorts`](.opencode/skills/faceless-shorts/SKILL.md) skill, using
OpenCode Go: one factual explainer and one story. It always saves both MP4s and thumbnails as a workflow
artifact and uploads them to YouTube by default. It is started by the chain (2 shorts per run) and can also be
triggered manually (set `upload_to_youtube` to `false` for a dry run).

`topic` defaults to `auto`: the fact short chooses its own subject, and the story short follows the
title it wrote. Type a topic instead to pin both videos to it. A run with one 3D style and one 2D style
takes roughly 1.5-2 hours on a hosted CPU runner; the 3D render is the slow part, not the model.
Manual runs can choose any model in the dropdown; all scheduled runs use the free
`opencode/deepseek-v4.1-flash-free` model (zero retention, no training).
See [`docs/faceless-shorts-ci.md`](docs/faceless-shorts-ci.md) for the Go credential, YouTube OAuth
setup, runner requirements, inputs, artifact locations, and both daily schedules.

## Kids long animation workflow

`.github/workflows/kids-long-video.yml` is a separate workflow for original 10-15 minute children's
animations. It runs once daily at 04:00 UTC and can also be triggered manually with `topic`, `length`
(10/12/15), a free model, voice, and visibility. It builds an isolated runtime from `shorts-factory/`,
writes a storyboard with original characters (public-domain rhymes only), renders 2D at 24 fps, and
uploads with `selfDeclaredMadeForKids: true`. It does not touch the Shorts workflows.
Runtime is roughly 1-3 hours per video, so expect one long video per day.
