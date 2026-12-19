# Faceless Shorts CI workflow

`.github/workflows/faceless-short.yml` generates **two** vertical Shorts with the vendored
[`faceless-shorts`](../.opencode/skills/faceless-shorts/SKILL.md) skill, then uploads both to YouTube by
default. It runs **4 times/day** on a schedule and can also be started manually (`workflow_dispatch`);
it does not run on pushes.

## Which workflow is which

There are two workflows, and they produce very different videos.

| | `shorts-factory.yml` (animated) | `faceless-short.yml` (skill) |
|---|---|---|
| Trigger | 4 scheduled runs/day + manual | 4 scheduled runs/day + manual |
| Renderer | `shorts-factory/` scripts: Piper TTS + headless Chrome canvas | the `faceless-shorts` skill: Kokoro + Whisper word timing + headless Chrome animation |
| Videos per run | 1 | 2 (one fact explainer, one story), both 25-60 s |
| Length | ~35-45 s | 90-110 spoken words, 10-12 cuts |
| Model | free `opencode-go/subq-savant-1.4-free` on schedule; any model manually | free `opencode-go/subq-savant-1.4-free` on schedule; any model manually |
| Upload | public on schedule, private on manual runs | public on schedule, private on manual runs |

The legacy `pipeline.yml` (Piper + rsvg) workflow has been removed. Both remaining workflows use the
repository's `YT_REFRESH_TOKEN`, which must be minted with `youtube.force-ssl`. That single scope covers
uploads, processing checks, and the custom thumbnail step.

## What the job does

1. Checks out the repository and installs Node.js 22, Python 3.11, ffmpeg, and the OpenCode CLI.
2. Runs the repository tests, then `faceless-shorts/scripts/setup.sh`.
3. Verifies the selected `opencode-go/<model>` is present in the authenticated Go catalog.
4. Runs OpenCode non-interactively twice: once for the **fact short**, once for the **story short**.
   Each run builds its own project with the skill, does the visual QA pass, and renders its own MP4
   and thumbnail. With `topic: auto`, the fact run picks from live YouTube autocomplete suggestions for
   fixed niche seeds (`why does`, `how does`, `science facts in english`, `body mysteries`,
   `everyday physics`), filtered against politics/celebrity/sport/breaking-news terms and the last 40
   published topic titles in `faceless-short/state/used_topics.json`; the story run follows the fact
   title. Signals are query phrases, not evidence — the script still requires well-established, checkable
   facts only. With any other `topic` value, both runs use that topic and demand/ledger prompts are skipped.
5. Collects both MP4s, both thumbnails, both scripts, and both QA contact sheets.
6. By default, uploads both shorts, waits for processing, and sets both custom thumbnails. Set
   `upload_to_youtube` to `false` to skip this. One upload failing does not cancel the other.
7. Always uploads the MP4s and thumbnails as a workflow artifact, whether YouTube upload ran or not.

## Quality bar

The skill needs the same discipline locally and in CI, so the workflow prompt enforces it and the
collection step verifies it.

- **Script**: 90-110 spoken words, 10-12 lines, one cut per line, `caps` chunks of 1-3 words with
  exactly one highlighted word, and a `sources` list of checkable references with URLs.
- **Shots**: `src/shots.js` is rewritten with one shot per line, `cut(i)` placement, and key moments
  on words with `Wd('word', line)`.
- **Build order**: voice → words → `capture.mjs check` (must print `CHECK OK`) → cues → `mix.py` →
  contact sheet.
- **QA**: the agent must open `review/all.jpg`, read the whole sheet, open key frames full size, fix
  what it finds, re-render the sheet and look again. It reports the issues it fixed.
- **Composition safety**: the frame is 1080x1920. Subjects must stay inside it with at least 90 px
  side margins, full-body figures keep their centres between x=300 and x=780, and nothing may be cut
  off at an edge after the camera punch-in or drift. The QA pass checks every tile's outer edges,
  because clipped figures and props were the visible defect in the first two-video run.
- **Hard gates in the collection step**: portrait video, 15-180 s duration, a real audio stream,
  non-silent audio, and a portrait JPEG thumbnail. A video shorter than 15 s means the script was too
  thin and the job fails instead of publishing a clip like that.

Style choice drives both look and render time. The defaults `inside-out` (fact) and `stick-story`
(story) are the 2D styles, so they render quickly on a hosted CPU runner. The 3D styles
(`deep-dive`, `night-file`, `tall-tale`) match a high-end local render but need software rendering:
in the first measured run, a 37 s `deep-dive` fact short took about 70 minutes and a 40 s
`stick-story` took about 29 minutes. The two-video run can therefore take well over an hour even
though the model bill is only cents. If speed matters, keep both styles 2D.

## Runner requirements

The default `ubuntu-latest` GitHub-hosted runner is sufficient:

- Node.js 22+, Python 3.10+, ffmpeg, and Google Chrome. The workflow installs Node/Python/ffmpeg and
  fails clearly if Chrome is missing.
- No GPU, Ollama, self-hosted runner, or local model assets are required. The skill uses Kokoro TTS and
  Whisper on CPU, plus headless Chrome for rendering.
- `setup.sh` downloads about 1 GB of free voice/Whisper models into `$HOME/.faceless-shorts` on each run.
  These files are not committed and are not included in artifacts.
- Timeouts: 30 minutes for setup, 210 minutes for generating both shorts, 90 minutes for YouTube, and
  360 minutes for the whole job.

A self-hosted runner works if it provides the same tools and can reach `opencode.ai`, YouTube, and the
model-download hosts. Do not point the workflow at a developer laptop.

## OpenCode Go setup

1. Subscribe to Go in the [OpenCode Console](https://opencode.ai/console) and copy an API key from the
   workspace that owns the subscription. A personal key is the simplest option; use a service account key
   only if your Go plan covers it.
2. Add the key as the repository secret **`OPENCODE_API_KEY`** under
   **Settings → Secrets and variables → Actions**.
3. No `opencode auth login` is needed in CI. The CLI reads `OPENCODE_API_KEY` for the `opencode-go`
   provider, and the workflow passes `--standalone` so the private server receives that environment.
4. The workflow pins `@opencode/cli@2.3.0`. Change the pin deliberately after testing a newer CLI.

Model references use `opencode-go/<id>` or `opencode/<id>`. Both workflow dropdowns now list all active
OpenCode Go models and all $0 OpenCode free models from the current catalog. Prices are per 1M tokens
(input/output); the $0 entries are free offers, not plan allowances.

- Go free: `opencode-go/subq-savant-1.4-free` (beta),
  `opencode-go/beam-contributor`, `opencode-go/iceman-contributor-free`
- OpenCode free: `opencode/muse-ember-1.1-free`, `opencode/subq-savant-1.4-free`,
  `opencode/flint-v1.1-free`, `opencode/tidepool-alpha-free`, `opencode/hy4-flash-free`,
  `opencode/iceman-free`, `opencode/deepseek-v4.1-flash-free`, `opencode/nemotron-3.5-super-vl-free`,
  `opencode/mimo-v2.6-flash-free`, `opencode/nemotron-3.5-lightning-free`, `opencode/big-pickle`
- Paid Go models include `opencode-go/glm-5.3-flash` (manual default), `glm-5.3`, `glm-5.4`,
  `mimo-v2.6-flash`, `mimo-v2.6-pro`, `minimax-m3`, `minimax-m3.1-flash`, `minimax-m4`,
  `deepseek-v4.1-flash`, `deepseek-v4.1-flash-fast`, `deepseek-v4-pro`, `qwen3.8-flash`, `qwen3.8-max`,
  `qwen3.7-plus`, `qwen4-max`, `gpt-5.6-luna`, `gpt-6-luna`, `claude-haiku-5-5`, `hy4-flash`, `hy4`,
  `longcat-2.5`, `kimi-k3`, `kimi-k3.1-pro`, `grok-4.7`, `step-5`, `gemini-4-argon`, and
  `muse-ember-1.1`. `gemini-4-argon` is by far the most expensive at $4/$20.

Scheduled and chained runs use only free models: `opencode-go/subq-savant-1.4-free` for both workflows,
with rotation through other free OpenCode models when a run fails transiently. Manual runs can pick any
listed model. Free offers are
limited-time; if an ID leaves your catalog, the faceless-short preflight fails and lists what is
available. The workflow never falls back to another provider or model.

Free model selections have separate usage limits. When a free limit is reached, OpenCode may stop before
the agent produces `renders/final.mp4`; retry with a paid Go model rather than a free model.

## YouTube OAuth setup

YouTube channel uploads use **user OAuth**, not a service account. A Google service account has no
YouTube channel, so it cannot upload to yours.

### Google Cloud

1. Create or select a Google Cloud project and enable **YouTube Data API v3**.
2. Configure the OAuth consent screen. Add the scope
   `https://www.googleapis.com/auth/youtube.force-ssl`.
   - `youtube.upload` alone is not enough: the workflow must call `videos.list` with
     `processingDetails` to wait for processing, and that method does not accept `youtube.upload`.
   - `youtube.force-ssl` covers `videos.insert`, `videos.list`, and `thumbnails.set`.
3. Create an OAuth client of type **Desktop app**. If you use a **Web application** client instead, add
   `http://127.0.0.1:8080` as an authorized redirect URI (or the exact `YT_REDIRECT_URI` you set).
4. Verify the target YouTube channel at <https://www.youtube.com/verify>. Custom thumbnails require a
   verified account.

### Get the refresh token

Run this locally, signed in as the account that owns the channel:

```bash
export YT_CLIENT_ID="..."
export YT_CLIENT_SECRET="..."
node scripts/get-youtube-refresh-token.mjs
```

Open the printed URL, approve the scope, and copy the printed refresh token. The helper listens only on
`127.0.0.1`, uses PKCE, `access_type=offline` and `prompt=consent`, and requests `youtube.force-ssl`.

Store these repository secrets:

| Secret | Purpose |
|---|---|
| `OPENCODE_API_KEY` | OpenCode Go API key used by the CLI |
| `YT_CLIENT_ID` | Google OAuth client ID |
| `YT_CLIENT_SECRET` | Google OAuth client secret |
| `YT_REFRESH_TOKEN` | Refresh token for the channel owner account |

Use a Go key with the narrowest permissions that still allow model requests. The generation process can
read its own environment, so do not give it a workspace-wide or billing key. The YouTube secrets are only
present in the upload step, never in the generation step.

If the OAuth consent screen is still in **Testing**, Google expires refresh tokens after 7 days. Publish
the app (and complete any verification Google requires for the sensitive scope) or re-run the helper
when uploads start failing with `invalid_grant`. A Brand Account channel must be authorized by an account
that can manage that channel.

The upload declares `selfDeclaredMadeForKids: false`. Change that in `scripts/youtube-upload.mjs` if your
content is directed to children. Review YouTube's synthetic/altered-media disclosure rules; the current
metadata does not set `status.containsSyntheticMedia`.

The API has a separate bucket of 100 `videos.insert` calls/day plus 10,000 units/day for other methods.
A thumbnail costs about 50 units and a processing poll 1, so 12 uploads/day fits the default upload
bucket. The channel's own daily upload limit still applies; check both if volume increases.

## Run the workflow

1. Open **Actions → Generate faceless Shorts → Run workflow**.
2. Leave `topic` as `auto` to let the fact run choose a fresh subject and the story run follow its
   title, or type a topic to seed both shorts with it.
3. Choose `fact_style` (default `inside-out`) and `story_style` (default `stick-story`).
4. Choose an OpenCode Go `model`.
5. `upload_to_youtube` defaults to `true`; choose `youtube_visibility`:
   - `private` (default)
   - `unlisted`
   - `public`
6. Set `upload_to_youtube` to `false` for a dry run; both shorts are still produced.

The workflow has only `contents: read` permission, no pull-request trigger, and secrets are scoped to the
individual generation/upload steps. Fork pull requests never receive these secrets.

## Scheduled runs

Scheduled events have no dispatch inputs, so both workflows use fixed settings; the **Run workflow**
dialog is unchanged and still lets you pick any input.

- `shorts-factory.yml`: 4 runs/day at `00:00, 06:00, 12:00, 18:00 UTC`. Uses `topic: auto`, `style: auto`,
  `model: opencode-go/subq-savant-1.4-free`, voice `piper:en_US-ryan-high`, `fps: 30`, and **public** upload.
  Topic selection is demand-fed: the script prompt receives Google Trends India RSS titles and YouTube
  autocomplete suggestions (fail-soft if either fetch fails), a recurring-series list from
  `shorts-factory/config.yaml`, the last 40 used topics to avoid, a first-beat hook rule, a
  curiosity-gap title rule, and packaging rules (title ≤60 chars, a concrete number/name/date when true,
  thumbnail text ≤3 words and never repeating the title). Titles over 60 chars and repeated thumbnail
  text are rejected and regenerated.
- `faceless-short.yml`: 4 runs/day at `03:30, 09:30, 15:30, 21:30 UTC`. Uses `topic: auto`,
  `fact_style: inside-out`, `story_style: stick-story`, `model: opencode-go/subq-savant-1.4-free`, and
  **public** upload. Each run makes two shorts, so this yields up to 8 shorts/day. Manual runs keep
  whatever visibility/model you pick in the dialog.

Weekly views review (manual — Studio data is not accessible from CI): export impressions, CTR,
average view duration, and returning-vs-new viewers per video, note the top 3 and bottom 3 topics,
and seed next week's manual runs from the winners. Private/unlisted uploads receive no browse, search,
or suggested impressions, which is why scheduled Shorts are public while kids-long stays unlisted until reviewed.

Together the two workflows produce up to **12 videos/day** (the safe state: 4 factory + 8 faceless).

When either workflow finishes successfully, a final step counts all runs created since UTC midnight
(Shorts factory = 1 video, faceless Shorts = 2) and, while the total is **below 12**, dispatches the
other workflow with the same fixed settings above. Starting either workflow manually therefore starts
a chain that alternates between the two until the daily cap is reached. Scheduled runs obey the same
cap, so cron and chaining together never exceed 12 videos/day. Both workflows need `actions: write`
permission for the dispatch.

GitHub's scheduler can delay or skip runs under load, and each workflow runs one job at a time.

## Artifacts and YouTube report

Open the workflow run and use the **Artifacts** section. The artifact is named
`faceless-shorts-<run id>-<attempt>` and is kept for 7 days. It contains:

| File | What it is |
|---|---|
| `fact-short.mp4` | the factual explainer |
| `story-short.mp4` | the story short |
| `fact-thumbnail.jpg` / `story-thumbnail.jpg` | the two 9:16 custom thumbnails |
| `fact-script.json` / `story-script.json` | title, narration, caption chunks, and sources |
| `fact-contact-sheet.jpg` / `story-contact-sheet.jpg` | the QA contact sheets, when produced |
| `fact-upload.json` / `story-upload.json` | per-video upload result when YouTube upload was requested |

Each upload report is written for upload, processing, and thumbnail failures after the OAuth
configuration is validated. On a thumbnail failure it records the video ID and `thumbnailApplied: false`;
the workflow fails rather than reporting a false success.

## Failure behavior

- Missing Chrome, ffmpeg, Node, Python, or the Go credential fails before generation.
- A missing or blocked Go model fails in the preflight with the available model list.
- The fact short and the story short are generated independently: if one fails, the other is still
  attempted and still collected.
- A missing final MP4 fails collection and preserves whatever files exist for inspection.
- A video shorter than 15 s or longer than 180 s fails the duration gate with a message to rewrite
  the script with 90-110 words over 10-12 lines.
- YouTube `invalid_grant`, quota/upload limits, processing failures, and thumbnail errors fail the job
  with a specific message. Processing is polled for up to 45 minutes per video.
- Thumbnail success requires both a non-empty `thumbnails.set` response and a follow-up `videos.list`
  read. The workflow does not report success from an empty 200 response.
- The thumbnail is set only after `processingDetails.processingStatus` is `succeeded`, as required by
  the YouTube API for Shorts.

## Updating the vendored skill

The skill is copied into `.opencode/skills/faceless-shorts` so the workflow never references a path on a
developer machine. OpenCode discovers project skills from `.opencode/skills` automatically.

To update it, copy the contents of your global skill directory
`~/.config/opencode/skills/faceless-shorts` over `.opencode/skills/faceless-shorts`, keeping the binary
assets (`style-sheet.png`, fonts, and vendor files). Do not add generated videos, narration audio, model
downloads, or credentials to the repository.
