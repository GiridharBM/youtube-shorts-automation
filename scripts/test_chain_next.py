"""python scripts/test_chain_next.py : simulate days of late, missed and failed runs."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from chain_next import VIDEOS, busy, due, last_made, made, next_run

FACTORY, FACELESS = "shorts-factory.yml", "faceless-short.yml"


def day(cap, late, fail=()):
    """Run one day; returns [(hour, workflow)] of runs that published."""
    queue = sorted((h + late(), w) for h, w in ((.6, FACELESS), (4.6, FACTORY), (8.6, FACELESS), (12.6, FACTORY)))
    done, starts = [], 0
    while queue:
        hour, name = queue.pop(0)
        count = sum(VIDEOS[w] for _, w in done)
        if hour >= 24 or count + VIDEOS[name] > cap:
            continue
        starts += 1
        if starts in fail:
            continue
        end = hour + (.5 if name == FACELESS else .15)
        done.append((end, name))
        after = next_run(count + VIDEOS[name], cap, min(end, 23.99), name)
        if after:
            queue = sorted(queue + [(end, after)])
    return done


total = lambda runs: sum(VIDEOS[w] for _, w in runs)
random.seed(4)
for cap in (0, 1, 3, 6, 8):
    for _ in range(300):
        assert total(day(cap, lambda: random.uniform(0, 6))) <= cap, "went over the limit"
for cap in (3, 6, 8):
    assert total(day(cap, lambda: 4.4)) == cap, f"a normal day should reach {cap}"
assert total(day(6, lambda: 4.4, fail=(1,))) == 6, "a failed run should be made up later"
assert due(6, 0.5) == 0 and due(6, 18) == 6 and due(6, 23) == 6

run = lambda i, w, event="schedule", who="GiridharBM", status="completed", end="success", at="2027-01-02T05:00:00Z": {
    "id": i, "path": f".github/workflows/{w}", "event": event, "actor": {"login": who}, "status": status,
    "conclusion": end, "created_at": at}
runs = [run(1, FACELESS), run(2, FACTORY, "workflow_dispatch", "github-actions[bot]"),
        run(3, FACTORY, "workflow_dispatch"), run(4, FACTORY, end="failure"), run(5, FACTORY, status="in_progress", end=None),
        run(6, FACTORY, at="2027-01-01T23:00:00Z"), run(7, "kids-long-video.yml"), run(9, FACTORY)]
assert made(runs, "2027-01-02", "9") == 4, "by hand, failed, yesterday, other workflows and this run must not count"
assert busy(runs) and not busy([r for r in runs if r["id"] != 5]), "only a running automatic run is busy"


def ticking(cap, ticks, fail=()):
    """A day driven by shorts-chain.yml: hourly checks (some lost), each run carrying the chain on."""
    done, free, starts = [], 0, 0
    for hour in ticks:
        name = next_run(total(done), cap, hour, done[-1][1] if done else FACTORY) if hour >= free else None
        while name:
            starts += 1
            hour += .5 if name == FACELESS else .15
            free = hour
            if starts in fail or hour >= 24:
                break
            done.append((hour, name))
            name = next_run(total(done), cap, hour, name)
    return done


assert {w for _, w in ticking(6, range(24))} == set(VIDEOS), "both workflows take turns"
older, newer = run(1, FACELESS, at="2027-01-02T05:00:00Z"), run(2, FACTORY, at="2027-01-02T06:00:00Z")
assert last_made([older, newer]) == FACTORY and last_made([older]) == FACELESS and last_made([]) == FACTORY
assert total(ticking(6, range(24))) == 6 and total(ticking(6, [17])) == 6, "one late check must be enough for a day"
assert total(ticking(6, range(24), fail=(1, 3))) == 6, "failed runs are made up"
for _ in range(500):
    cap = random.choice((1, 3, 6, 8, 12))
    assert total(ticking(cap, sorted(random.uniform(0, 24) for _ in range(random.randint(1, 24))))) <= cap
assert total(ticking(12, range(24))) == 12 and total(ticking(12, range(24), fail=(2, 5))) == 12, "12 must be reachable"
print("chain ok; a normal day at 12:", [(round(h, 1), w.split("-")[0]) for h, w in ticking(12, range(24))])
