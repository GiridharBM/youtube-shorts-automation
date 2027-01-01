"""Keep the two Shorts workflows going until the day's limit is reached.

  python chain_next.py gate    may this automatic run go ahead? writes go=true|false to GITHUB_OUTPUT
  python chain_next.py chain   after a run: wait a while, then start the other workflow
  python chain_next.py tick    from shorts-chain.yml: start the chain if nothing is going

The limit is the repository variable DAILY_VIDEOS (Settings > Secrets and variables > Actions > Variables), 6 if unset, at most 12.
Days are UTC, like the free picture allowance. Runs a person starts by hand always go ahead and are not counted;
public ones also carry the chain on, private tests do not.
An automatic run first checks that free pictures are left. If not, it waits for them instead of failing: the allowance
does not come back at 00:00 UTC as documented, but at some time around midday UTC.
GitHub fires even an hourly timer only every 5 to 8 hours, so the timer merely begins a day; the chain does the rest.
"""
import json
import math
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CHECK_EVERY, CHECKS = 30, 10  # minutes between looks for free pictures, and how many; a job may last six hours
AFTER_FAILURE = 90  # longer after a failure: a used-up free limit needs time
VIDEOS = {"shorts-factory.yml": 1, "faceless-short.yml": 2}
MODEL = "opencode/deepseek-v4.1-flash-free"
INPUTS = {
    "shorts-factory.yml": {"topic": "auto", "style": "anime-film", "model": MODEL, "voice": "kokoro:af_heart",
                           "upload_to_youtube": "true", "youtube_visibility": "public", "fps": "30"},
    "faceless-short.yml": {"topic": "auto", "fact_style": "painted-story", "story_style": "painted-story",
                           "look": "anime-film", "model": MODEL, "upload_to_youtube": "true",
                           "youtube_visibility": "public", "upload_from_artifact_id": ""},
}


def pause(cap: int) -> int:
    """Minutes between one run and the next: a day's videos are spread over about ten hours, never sent in a burst."""
    return max(30, min(300, 900 // max(1, cap)))


def limit() -> int:
    try:
        return max(0, min(int(os.environ.get("DAILY_VIDEOS") or 6), 12))
    except ValueError:
        return 6


def last_made(runs: list) -> str:
    """The workflow of the newest automatic run, so the next one can be the other. A first day starts with two videos."""
    for run in sorted(runs, key=lambda r: r["created_at"], reverse=True):
        name = run["path"].split("@")[0].rsplit("/", 1)[-1]
        if name in VIDEOS and (run["event"] == "schedule" or run["actor"]["login"] == "github-actions[bot]"):
            return name
    return "shorts-factory.yml"


def busy(runs: list) -> bool:
    """An automatic run is still going; it will continue the chain itself when it ends."""
    return any(run["status"] != "completed" and run["path"].split("@")[0].rsplit("/", 1)[-1] in VIDEOS
               and (run["event"] == "schedule" or run["actor"]["login"] == "github-actions[bot]") for run in runs)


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


def next_run(count: int, cap: int, this: str):
    """The workflow to start now, or None. The two alternate; the small one fills a last single slot."""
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


def today(own: str) -> int:
    return made(api("runs?per_page=100")["workflow_runs"], datetime.now(timezone.utc).strftime("%Y-%m-%d"), own)


def start(name: str) -> None:
    api(f"workflows/{name}/dispatches", {"ref": "main", "inputs": INPUTS[name]})


def pictures_left() -> bool:
    """False only when Cloudflare says the free allowance is used up. Any other trouble is left for the run itself to report."""
    tool = Path(__file__).resolve().parents[1] / ".opencode/skills/faceless-shorts/styles/painted-story/example/tools/art.mjs"
    got = subprocess.run(["node", str(tool), "--test"], capture_output=True, text=True, encoding="utf-8", timeout=420)
    print(got.stdout + got.stderr)
    return got.returncode == 0 or "daily free allocation" not in got.stderr


def utc_day() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def wait_for_pictures(left=pictures_left, sleep=time.sleep, day=utc_day) -> bool:
    """True when the run can go ahead, False when a fresh run should take over (five hours passed, or a new day began)."""
    began = day()
    for check in range(CHECKS):
        if left():
            return day() == began
        print(f"No free pictures left. Checking again in {CHECK_EVERY} minutes ({check + 1} of {CHECKS}).", flush=True)
        sleep(CHECK_EVERY * 60)
    return False


def main() -> None:
    mode, this, cap, own = sys.argv[1], os.environ.get("THIS_WORKFLOW", ""), limit(), os.environ["GITHUB_RUN_ID"]
    automatic = os.environ.get("GITHUB_EVENT_NAME") == "schedule" or os.environ.get("GITHUB_ACTOR") == "github-actions[bot]"

    if mode == "tick":
        runs = api("runs?per_page=100")["workflow_runs"]
        count = today("")
        name = None if busy(runs) else next_run(count, cap, last_made(runs))
        if name:
            start(name)
        say(f"**Today: {count} of {cap} videos.** " + (f"Started {name}." if name else
            "The chain is already going." if busy(runs) else "Daily limit reached."))

    elif mode == "gate":
        go = True
        if automatic:
            count = today(own)
            go = count + VIDEOS[this] <= cap
            say(f"**Today: {count} of {cap} videos.** " + ("Making more." if go else "Daily limit reached, so this run is skipped."))
            if go and not wait_for_pictures():
                # Cancelled runs are not counted as videos, and the new one is counted on the right day.
                say("Still no free pictures, or a new day began. A fresh run takes over from here.")
                api(f"runs/{own}/cancel", {})
                start(this)
                go = False
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(f"go={'true' if go else 'false'}\nday={datetime.now(timezone.utc):%Y-%m-%d}\n")

    elif not automatic and os.environ.get("VISIBILITY") != "public":
        say("A private test, so the chain does not continue from here.")

    else:
        good = os.environ.get("RESULT") == "success"
        minutes = pause(cap) if good else AFTER_FAILURE
        say(f"This run {'finished' if good else 'failed'}. Next one in {minutes} minutes.")
        time.sleep(minutes * 60)
        # Counted after the pause: it may be a new day by now.
        count = today(own) + (VIDEOS[this] if good and os.environ.get("DAY") == datetime.now(timezone.utc).strftime("%Y-%m-%d") else 0)
        name = next_run(count, cap, this)
        if name:
            start(name)
        say(f"**Today: {count} of {cap} videos.** " + (f"Started {name}." if name else "Daily limit reached; a new day begins at 00:00 UTC."))


if __name__ == "__main__":
    main()
