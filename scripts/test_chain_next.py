"""python scripts/test_chain_next.py : simulate days of slow timers and failed runs."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from chain_next import AFTER_FAILURE, VIDEOS, busy, last_made, made, next_run, pause

FACTORY, FACELESS = "shorts-factory.yml", "faceless-short.yml"


def day(cap, ticks, fail=()):
    """One day: the timer only begins; every run then starts the next. Returns [(hour, workflow)] that published."""
    done, free, starts = [], 0, 0
    for hour in ticks:
        name = next_run(total(done), cap, done[-1][1] if done else FACTORY) if hour >= free else None
        while name and hour < 24:
            starts += 1
            hour += 0.9 if name == FACELESS else 0.3
            bad = starts in fail
            if not bad and hour < 24:
                done.append((hour, name))
            hour += (AFTER_FAILURE if bad else pause(cap)) / 60
            free = hour
            name = next_run(total(done), cap, name)
    return done


total = lambda runs: sum(VIDEOS[w] for _, w in runs)
random.seed(4)
for _ in range(1500):
    cap = random.choice((0, 1, 3, 6, 8, 12))
    got = day(cap, sorted(random.uniform(0, 24) for _ in range(random.randint(1, 5))), {random.randint(1, 9) for _ in range(random.randint(0, 3))})
    assert total(got) <= cap, "went over the limit"
for cap in (1, 3, 6, 8, 12):
    assert total(day(cap, [2])) == cap, "one start must carry a whole day"
assert total(day(12, [2], {1, 3, 4})) == 12, "the chain must survive failures"
assert {w for _, w in day(6, [5])} == set(VIDEOS), "both workflows take turns"

run = lambda i, w, event="schedule", who="GiridharBM", status="completed", end="success", at="2027-01-02T05:00:00Z": {
    "id": i, "path": f".github/workflows/{w}", "event": event, "actor": {"login": who}, "status": status,
    "conclusion": end, "created_at": at}
runs = [run(1, FACELESS), run(2, FACTORY, "workflow_dispatch", "github-actions[bot]"),
        run(3, FACTORY, "workflow_dispatch"), run(4, FACTORY, end="failure"), run(5, FACTORY, status="in_progress", end=None),
        run(6, FACTORY, at="2027-01-01T23:00:00Z"), run(7, "kids-long-video.yml"), run(9, FACTORY)]
assert made(runs, "2027-01-02", "9") == 4, "by hand, failed, yesterday, other workflows and this run must not count"
assert busy(runs) and not busy([r for r in runs if r["id"] != 5]), "only a running automatic run is busy"
older, newer = run(1, FACELESS, at="2027-01-02T05:00:00Z"), run(2, FACTORY, at="2027-01-02T06:00:00Z")
assert last_made([older, newer]) == FACTORY and last_made([older]) == FACELESS and last_made([]) == FACTORY
print("chain ok; a day at 8:", [(round(h, 1), w.split("-")[0]) for h, w in day(8, [5])])

import os
import chain_next
os.environ.pop("DAILY_VIDEOS", None)
assert chain_next.limit() == 6 and chain_next.pause(6) == 150, "six a day, two and a half hours apart"

# Waiting for free pictures
from chain_next import CHECKS, wait_for_pictures
slept = []
answers = iter([False, False, True])
assert wait_for_pictures(lambda: next(answers), slept.append, lambda: "a") and slept == [1800, 1800], "waits, then goes on"
slept.clear()
assert not wait_for_pictures(lambda: False, slept.append, lambda: "a") and len(slept) == CHECKS and sum(slept) < 5.5 * 3600
days = iter(["a", "b"])
assert not wait_for_pictures(lambda: True, slept.append, lambda: next(days)), "a new day needs a fresh run"

import tempfile
calls, real = [], (chain_next.api, chain_next.wait_for_pictures)
chain_next.api = lambda path, body=None: calls.append(path) or {"workflow_runs": []}
out = tempfile.mkstemp()[1]
os.environ.update(GITHUB_RUN_ID="7", GITHUB_ACTOR="github-actions[bot]", THIS_WORKFLOW=FACTORY, GITHUB_OUTPUT=out)
os.environ.pop("GITHUB_STEP_SUMMARY", None)
for ready, want in ((True, "go=true"), (False, "go=false")):
    calls.clear()
    chain_next.wait_for_pictures = lambda ready=ready: ready
    sys.argv = ["chain_next.py", "gate"]
    chain_next.main()
    assert Path(out).read_text().strip().splitlines()[-2] == want
    assert ("runs/7/cancel" in calls) == (not ready) and (f"workflows/{FACTORY}/dispatches" in calls) == (not ready)
chain_next.api, chain_next.wait_for_pictures = real
print("waiting for pictures ok")
