"""Situations people already watch, minus the ones this channel has covered.

  python topic_ideas.py [count]    prints unused ideas, one per line

Ranked on 2026-12-30 from YouTube search: how many of the top 25 Shorts on each subject passed 100,000 and 10,000 views.
"weight" is that score, so busy subjects come up more often. Re-check every couple of months.
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGERS = [ROOT / "shorts-factory/state/used_topics.json", ROOT / "faceless-short/state/used_topics.json"]
IDEAS = [  # (weight, words that mean it is already used, situation)
    (13, "crocodile|alligator", "a crocodile grabs you at the river's edge"),
    (10, "escalator", "an escalator suddenly speeds up or collapses under you"),
    (9, r"\bcave\b", "you are stuck in a narrow cave passage"),
    (7, "brakes?", "your car brakes fail on a steep hill"),
    (7, "whale", "a whale scoops you up while you are kayaking"),
    (6, "giant wave|rogue wave", "a giant wave hits your ship"),
    (6, r"\bbear\b", "a grizzly bear charges at you"),
    (6, "mountain lion|cougar", "a mountain lion follows you on a trail"),
    (6, "power ?lines?", "a power line falls on your car"),
    (6, "snake", "you wake up next to a venomous snake"),
    (5, r"\blion\b(?<!mountain lion)", "a lion walks up to your tent"),
    (5, "scorpion", "a scorpion is inside your boot"),
    (5, "earthquake", "an earthquake hits while you are in a tall building"),
    (4, "polar bear", "a polar bear spots you on the ice"),
    (4, "hippo", "a hippo surfaces beside your boat"),
    (4, "gorilla", "a silverback gorilla charges at you"),
    (4, "jellyfish", "you swim into a swarm of jellyfish"),
    (4, "asteroid|meteor", "a meteor explodes above your city"),
    (3, "parachute|skydiv", "your parachute does not open"),
    (3, "piranha", "you fall into a river full of piranhas"),
    (3, "electric eel", "you step on an electric eel"),
    (3, "train track|railway", "your car stalls on the train tracks"),
    (3, "wasp|hornet|killer bee", "you disturb a giant hornet nest"),
    (3, "shark", "a shark circles you in open water"),
    (3, "kangaroo", "a wild kangaroo wants to fight you"),
    (2, "anaconda|python", "an anaconda wraps around your leg"),
    (2, "black widow|spider", "a black widow spider is on your hand"),
    (2, r"sink(s|ing)? (car|in water)|car .*(sink|water)", "your car sinks into a lake"),
    (2, "jungle|rainforest", "you are lost in the jungle at night"),
    (2, "sinking ship|ship .*sink", "your ship is sinking"),
    (2, "desert island|stranded", "you wake up on a desert island"),
    (2, "buried", "sand buries you up to your neck at the beach"),
    (1, "roller ?coaster", "your roller coaster stops upside down"),
    (1, "moose", "a moose charges at you in the snow"),
    (1, "avalanche", "an avalanche is coming down behind you"),
    (1, "volcano|lava", "a volcano erupts while you are hiking on it"),
    (1, "ski lift|chairlift", "you are left on a ski lift overnight"),
    (1, r"\bwolf|wolves\b", "a pack of wolves surrounds you"),
    (1, "lightning", "lightning is about to strike near you"),
    (1, "overboard", "you fall off a cruise ship at night"),
    (1, "sinkhole", "a sinkhole opens under your street"),
    (1, "submarine", "your submarine loses power in the deep ocean"),
    (1, "thin ice|frozen lake|through ice", "you fall through the ice on a frozen lake"),
    (1, "wildfire|forest fire", "a wildfire surrounds your car"),
    (1, "bridge", "the bridge you are driving on starts to collapse"),
    (1, "hurricane", "you are caught in the eye of a hurricane"),
    (1, "desert(?! island)", "your car breaks down in the middle of the desert"),
    (1, "flash flood|flood", "a flash flood catches you in a canyon"),
]


def used_titles() -> str:
    out = []
    for path in LEDGERS:
        if path.exists():
            for t in json.loads(path.read_text(encoding="utf-8")).get("topics", []):
                out += [str(t.get("title", "")), str(t.get("topic", ""))] if isinstance(t, dict) else [str(t)]
    return "\n".join(out)


def unused(count: int = 6, rng=random) -> list:
    seen = used_titles()
    left = [i for i in IDEAS if not re.search(i[1], seen, re.I)]
    picked = []
    while left and len(picked) < count:
        idea = rng.choices(left, weights=[i[0] for i in left])[0]
        left.remove(idea)
        picked.append(idea[2])
    return picked


if __name__ == "__main__":
    print("\n".join(unused(int(sys.argv[1]) if len(sys.argv) > 1 else 6)))
