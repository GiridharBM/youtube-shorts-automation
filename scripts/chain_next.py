"""Keep the two Shorts workflows going until the day's limit is reached.

  python chain_next.py gate    may this automatic run go ahead? writes go=true|false to GITHUB_OUTPUT
  python chain_next.py chain   after a run: start the next one if the day is behind plan

The limit is the repository variable DAILY_VIDEOS (Settings > Secrets and variables > Actions > Variables), 6 if unset.
Days are UTC, like the free picture allowance. Runs a person starts by hand always go ahead and are not counted.
GitHub starts scheduled runs hours late, so the chain, not the clock, is what gets the day finished.
"""
import json
import math
import os
import sys
import urllib.request
from datetime import datetime, timezone

VIDEOS = {"shorts-factory.yml": 1, "faceless-short.yml": 2}
MODEL = "opencode/deepseek-v4.1-flash-free"
INPUTS = {
    "shorts-factory.yml": {"topic": "auto", "style": "anime-film", "model": MODEL, "voice": "kokoro:af_heart",
                           "upload_to_youtube": "true", "youtube_visibility": "public", "fps": "30"},
    "faceless-short.yml": {"topic": "auto", "fact_style": "painted-story", "story_style": "painted-story",
                           "look": "anime-film", "model": MODEL, "upload_to_youtube": "true",
                           "youtube_visibility": "public", "upload_from_artifact_id": ""},
}


def limit() -> int:
    try:
        return max(0, min(int(os.environ.get("DAILY_VIDEOS") or 6), 12))
    except ValueError:
        return 6


def due(cap: int, hour: float) -> int:
    """Videos that should be out by this hour, spread between 01:00 and 18:00 UTC."""
    return math.ceil(cap * min(1.0, max(0.0, (hour - 1) / 17)))


def made(runs: list, today: str, own: str) -> int:
    """Videos from other automatic runs today: finished ones, and ones still going."""
    total = 0
    for run in runs:
        name = run["path"].split("@")[0].rsplit("/", 1)[-1]
        automatic = run["event"] == "schedule" or run["actor"]["login"] == "github-actions[bot]"
        alive = run["status"] != "completed" or run["conclusion"] == "success"
        if name in VIDEOS and automatic and alive and run["created_at"][:10] == today and str(run["id"]) != own:
            total += VIDEOS[name]
    return total


def next_run(count: int, cap: int, hour: float, this: str):
    """The workflow to start now, or None. The two alternate; the small one fills a last single slot."""
    if count >= min(cap, due(cap, hour)):
        return None
    other = next(name for name in VIDEOS if name != this)
    for name in (other, "shorts-factory.yml"):
        if count + VIDEOS[name] <= cap:
            return name
    return None


def api(path: str, body=None):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/{path}",
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "User-Agent": "shorts-chain"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        text = resp.read()
    return json.loads(text) if text else None


def say(text: str) -> None:
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(text + "\n\n")


def main() -> None:
    now = datetime.now(timezone.utc)
    this, cap = os.environ["THIS_WORKFLOW"], limit()
    automatic = os.environ.get("GITHUB_EVENT_NAME") == "schedule" or os.environ.get("GITHUB_ACTOR") == "github-actions[bot]"
    if sys.argv[1] == "gate":
        go = True
        if automatic:
            count = made(api("runs?per_page=100")["workflow_runs"], now.strftime("%Y-%m-%d"), os.environ["GITHUB_RUN_ID"])
            go = count + VIDEOS[this] <= cap
            say(f"**Today: {count} of {cap} videos.** " + ("Making more." if go else "Daily limit reached, so this run is skipped."))
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(f"go={'true' if go else 'false'}\n")
        return
    if not automatic:
        say("Started by hand, so the chain does not continue from here.")
        return
    count = VIDEOS[this] + made(api("runs?per_page=100")["workflow_runs"], now.strftime("%Y-%m-%d"), os.environ["GITHUB_RUN_ID"])
    name = next_run(count, cap, now.hour + now.minute / 60, this)
    if name:
        api(f"workflows/{name}/dispatches", {"ref": "main", "inputs": INPUTS[name]})
        say(f"**Today: {count} of {cap} videos.** Behind plan, so {name} was started.")
    else:
        say(f"**Today: {count} of {cap} videos.** " + ("Daily limit reached." if count >= cap else "On plan; the next scheduled run continues."))


if __name__ == "__main__":
    main()
