"""Dispatch the paired Shorts workflow only to fill a missed scheduled slot."""
import json
import os
import urllib.request
from datetime import datetime, timezone

BASE = "https://api.github.com/repos/" + os.environ["GITHUB_REPOSITORY"] + "/actions"
HEADERS = {
    "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
    "Accept": "application/vnd.github+json",
    "User-Agent": "opencode",
}
CAP = 12
# Cumulative videos the 8 scheduled runs should have produced by each UTC hour.
SLOTS = ((0, 1), (3.5, 3), (6, 4), (9.5, 6), (12, 7), (15.5, 9), (18, 10), (21.5, 12))
MIN_GAP_MINUTES = 150

now = datetime.now(timezone.utc)
midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
expected = max((v for h, v in SLOTS if h <= now.hour + now.minute / 60), default=0)
runs = json.load(urllib.request.urlopen(
    urllib.request.Request(BASE + "/runs?per_page=100", headers=HEADERS), timeout=30))["workflow_runs"]
videos, last = 0, None
for run in runs:
    if run["conclusion"] != "success":
        continue
    created = datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))
    if created < midnight:
        continue
    if run["path"].endswith("shorts-factory.yml"):
        videos += 1
    elif run["path"].endswith("faceless-short.yml"):
        videos += 2
    else:
        continue
    if last is None or created > last:
        last = created

print(f"Videos today: {videos}/{CAP}, expected by now: {expected}")
if videos >= CAP or videos >= expected:
    print("No missed slot to fill; stopping chain.")
elif last and (now - last).total_seconds() < MIN_GAP_MINUTES * 60:
    print("Last upload too recent; stopping chain to avoid a burst.")
else:
    body = {"ref": "main", "inputs": json.loads(os.environ["NEXT_INPUTS"])}
    req = urllib.request.Request(
        BASE + "/workflows/" + os.environ["NEXT_WORKFLOW"] + "/dispatches",
        data=json.dumps(body).encode(),
        headers={**HEADERS, "Content-Type": "application/json"},
        method="POST",
    )
    urllib.request.urlopen(req, timeout=30)
    print("Dispatched", os.environ["NEXT_WORKFLOW"])
