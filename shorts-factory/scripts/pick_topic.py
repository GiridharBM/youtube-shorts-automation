#!/usr/bin/env python3
"""Ask opencode for the next Short: topic, title, description, tags, beats.

opencode is the only "AI API" in this pipeline. It is driven headlessly via
`opencode run`, which prints the model's answer to stdout. We ask for strict
JSON, strip any terminal noise, brace-match the object out of the output and
validate it. Malformed output and transient opencode server errors are retried,
rotating through free OpenCode models when a free model was selected.

Output: build/script.json
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts"))
import topic_ideas
from common import (BUILD, STATE, die, load_config, log, read_json, strip_ansi,
                    same_topic, token_set, write_json)

FREE_FALLBACKS = [
    "opencode/deepseek-v4.1-flash-free",
    "opencode/hy4-flash-free",
    "opencode/mimo-v2.6-flash-free",
]

PROMPT = """You are the writer for a faceless YouTube Shorts channel.

NICHE: {niche}
AUDIENCE: {audience}
TONE: {tone}
LANGUAGE: {language}

Pick ONE topic in this niche and write the full script for a single vertical
short-form video.

SERIES (recurring formats — choose the one that fits best and make a new episode of it):
{series}

SITUATIONS (a large audience already watches these; build the video on ONE of them):
{suggestions_block}

Hard rules:
- Do NOT reuse or rephrase any of these already-published topics (from both Shorts
  workflows):
{used}
- Put the viewer ("you") in one specific place with one specific danger. Show what
  goes wrong first, the instinct that makes it worse, then what actually works.
- Survival steps must match current official advice (Red Cross, Ready.gov, National
  Weather Service, coast guard, park services). If you are not certain, leave it out.
- No illness or medicine topics, no crime, no weapons, no real disasters with real
  victims, no gore, and nothing a viewer could copy to put themselves in danger.
- Narration must total about {target_words} words across exactly {beats} beats.
- Beat 1 is the hook: under 10 words, naming the danger itself in plain words, so a
  stranger understands it in one second and needs to know what happens.
  The first picture is the danger at its worst moment, huge and close, filling
  the frame (the jaws already open, the wave already curling), with the
  hero right in front of it. Never begin with a calm scene.
  No greetings, no "in this video", no "welcome back", no channel name.
- Every factual claim must be true and checkable. If you are not certain a
  number is right, leave the number out and describe it qualitatively instead.
- Write for the ear: short sentences, concrete nouns, present tense, no lists
  read aloud, no emoji anywhere in the narration.
- The last beat ends on a thought that makes a rewatch feel worth it. Do not
  say "like and subscribe".
- Title: 25-50 characters before #Shorts, in plain words a ten-year-old would search
  for. Start with "What If", "How To Survive", "How To Escape", "If" or "Never" and
  name the danger: "How To Escape A Crocodile", "What If Your Brakes Fail?". No clever
  or poetic titles, no names, no false claims.
- Description: two plain sentences naming the danger and what the viewer learns, then
  4-5 hashtags: #Shorts #survival plus the danger itself (#crocodile #wildlife).
- Packaging: the first beat's overlay is the
  thumbnail text: at most 3 words, and it must NOT repeat the title's words — it
  says what the title does not.
- "overlay" is 2-5 words of BIG on-screen text for that beat. It is not the
  narration. It must be punchy and readable at a glance.
- "visual" is a short noun phrase naming the concrete object/scene for that
  beat, used to pick artwork. No camera directions.
- "hero" is one sentence describing the person who lives through this, used in every
  picture: a first name, age, hair, face, and ONE bold coloured garment. This time it
  is {hero}. Invent the name, hair and face to fit.
  Keep the face plain and unhurt: no scars, cuts, bruises, blood, tattoos, make-up
  or jewellery, here or in any picture. The painter turns them into wounds.
  The narration still says "you" and never says the name.
- "art" is exactly {per_beat} picture descriptions for that beat, 20-35 words each, written
  like a novelist describing one frozen moment. An illustrator who cannot hear the
  narration paints them. Rules: the hero or the danger itself must be in every picture, large, and doing something:
  climbing, bracing, shouting, crawling, staring at the rising water. Show the
  hero's face in at least half of them, with the feeling written in: wide-eyed, jaw
  clenched, gasping. Nobody smiles or looks calm until they are safe. At least four
  pictures show the danger at full size with the hero small inside it: the whole
  shaft, slope, wave or storm, seen from outside, above or below. Use bold colour and one clear light source.
  Never an empty room, hallway or door, never a close-up of hands, an object alone,
  or a figure only seen from behind. Nothing may hide a face or head.
  Keep hands simple: empty, or holding one thing. Never describe what both hands do.
  Write the hero's first name whenever they appear, and name the place in full in
  every description ("inside a steel elevator", not "the car"). One moment per picture, a
  different view each time (wide, low angle, close on the face, from above).
  Describe only what is there: "no light" paints a light, so write "a pitch-black
  room". Never ask for text, labels, numbers, logos, split screens, gore, or a real
  person's likeness.

Answer straight away from what you know. Do not search the web, run code or write
files. Return ONE JSON object and nothing else. No markdown fence, no commentary.
Schema:
{{
  "topic": "short slug-like description of the subject, max 10 words",
  "title": "YouTube title, max {max_title} chars, ends with #Shorts",
  "description": "2-3 sentence description, then 3-5 hashtags on a new line",
  "tags": ["8-12 lowercase youtube tags"],
  "hero": "Name, age, hair, face, one bold coloured garment",
  "beats": [
    {{"text": "narration for this beat",
      "overlay": "BIG ON SCREEN TEXT",
      "visual": "concrete scene or object",
      "art": ["picture description", "second picture, different view"]}}
  ]
}}
"""


def _fetch(url: str, timeout: int = 8) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def random_hero() -> str:
    """A different kind of person each time; left alone, the model reuses one."""
    who = random.choice(["a girl of about seventeen", "a man in his twenties", "a woman in her thirties",
                         "a man in his forties", "a woman in her fifties", "a man of about seventy"])
    wears = random.choice(["a red parka", "an orange work jacket", "a mustard yellow raincoat", "a scarlet scarf and coat",
                           "a bright green anorak", "a turquoise jacket", "a crimson hooded sweater", "a golden puffer jacket"])
    return f"{who} in {wears}"


def fetch_suggestions(seeds: list[str]) -> list[str]:
    """YouTube autocomplete suggestions for a few seed queries. Fail-soft."""
    out: list[str] = []
    for seed in seeds[:4]:
        try:
            q = urllib.parse.quote(seed)
            raw = _fetch(f"https://suggestqueries.google.com/complete/search?client=firefox&q={q}", timeout=5)
            for s in json.loads(raw)[1][:6]:
                if s not in out:
                    out.append(s)
        except Exception:  # noqa: BLE001
            continue
    return out


def opencode_binary() -> str:
    exe = shutil.which("opencode")
    if not exe:
        die("`opencode` is not on PATH. Install it with: "
            "curl -fsSL https://opencode.ai/install | bash")
    return exe


def extract_json(text: str) -> str | None:
    """Pull the first balanced {...} out of noisy CLI output."""
    text = strip_ansi(text)
    # Drop a markdown fence if the model added one anyway.
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if fence:
        return fence.group(1)
    start = text.find("{")
    while start != -1:
        depth, in_str, esc = 0, False, False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start:i + 1]
        start = text.find("{", start + 1)
    return None


def ask_opencode(prompt: str, cfg: dict, model: str | None = None) -> str:
    exe = opencode_binary()
    cmd = [exe, "run"]
    model = model or (cfg["opencode"].get("model") or "").strip()
    if model:
        cmd += ["--model", model]
    extra = (cfg["opencode"].get("extra_args") or "").strip()
    if extra:
        cmd += extra.split()
    cmd.append(prompt)

    # Run in an empty throwaway dir: opencode is a coding agent, and we do not
    # want it reading or touching the repo while it is just writing copy.
    with tempfile.TemporaryDirectory(prefix="oc-") as tmp:
        # A web search asks the user to pick a provider, which nobody can do in CI,
        # and the cancelled question ends the whole run. Writing needs no tools.
        write_json(pathlib.Path(tmp) / "opencode.json", {
            "$schema": "https://opencode.ai/config.json", "websearch": False,
            "permission": {"bash": "deny", "edit": "deny", "webfetch": "deny", "websearch": "deny"}})
        log(f"$ opencode run (model={model or 'default'}) in {tmp}")
        proc = subprocess.run(
            cmd, cwd=tmp, capture_output=True, text=True, timeout=600,
            env={**os.environ, "NO_COLOR": "1", "CI": "1"},
        )
    if proc.returncode != 0:
        detail = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-3000:]
        sys.stderr.write(f"opencode exited {proc.returncode}: {detail}\n")
        return ""
    return proc.stdout or ""


def validate(data: dict, cfg: dict, used: list[str]) -> list[str]:
    problems: list[str] = []
    for key in ("topic", "title", "description", "tags", "hero", "beats"):
        if not data.get(key):
            problems.append(f"missing `{key}`")
    if problems:
        return problems
    seen = " ".join([str(data["hero"])] + [str(a) for b in data["beats"] if isinstance(b, dict) for a in (b.get("art") or [])])
    hurt = re.search(r"\b(scars?|scarred|wounds?|wounded|bleeding|blood|bloody|bruis\w+|gash\w*|tattoos?)\b", seen, re.I)
    if hurt:
        problems.append(f"hero or art mentions {hurt[0]!r}; keep everyone unhurt and unmarked")
    want = int(cfg["script"]["beats"])
    beats = data["beats"]
    if not isinstance(beats, list) or not (want - 1 <= len(beats) <= want + 1):
        problems.append(f"need ~{want} beats, got {len(beats) if isinstance(beats, list) else '?'}")
    else:
        for i, b in enumerate(beats):
            if not isinstance(b, dict) or not b.get("text"):
                problems.append(f"beat {i} has no text")
            if not str(b.get("overlay", "")).strip():
                b["overlay"] = " ".join(str(b.get("text", "")).split()[:3]).upper()
            if not str(b.get("visual", "")).strip():
                b["visual"] = data["topic"]
            art = b.get("art")
            art = [str(a).strip() for a in art if str(a).strip()] if isinstance(art, list) else []
            b["art"] = art or [f"{b['visual']}, wide view", f"{b['visual']}, extreme close-up"]

    words = sum(len(str(b.get("text", "")).split()) for b in beats if isinstance(b, dict))
    if not (0.6 * cfg["script"]["target_words"] <= words <= 1.6 * cfg["script"]["target_words"]):
        problems.append(f"narration is {words} words, target {cfg['script']['target_words']}")

    title = str(data["title"])
    if not re.match(r"(what if|how to|how do|if |never )", title.strip(), re.I):
        problems.append('title must start with "What If", "How To Survive", "How To Escape", "If" or "Never"')
    if len(re.findall(r"#\w+", str(data["description"]))) < 3:
        problems.append("description needs 4-5 hashtags on its last line")
    if len(title) > int(cfg["script"]["max_title_chars"]):
        problems.append(f"title too long ({len(title)} chars, max {cfg['script']['max_title_chars']})")

    # Packaging pair: the thumbnail text (first overlay) must say something new.
    first_overlay = str(beats[0].get("overlay", "")) if beats and isinstance(beats[0], dict) else ""
    if first_overlay and len(first_overlay.split()) > 3:
        problems.append("first overlay has more than 3 words (thumbnail text)")
    t_words, o_words = token_set(title), token_set(first_overlay)
    if t_words and o_words and len(t_words & o_words) / len(o_words) > 0.5:
        problems.append(f"thumbnail overlay repeats the title: {first_overlay!r}")

    # Reject anything that overlaps too much with what we already published.
    for old in used:
        if same_topic(data["topic"], old) or same_topic(title, old):
            problems.append(f"topic too close to published topic: {old!r}")
            break
    return problems


def main() -> None:
    cfg = load_config()
    BUILD.mkdir(parents=True, exist_ok=True)

    used = []
    for path in (STATE, pathlib.Path(__file__).resolve().parents[2] / "faceless-short/state/used_topics.json"):
        ledger = read_json(path, {"topics": []}) or {"topics": []}
        for t in ledger.get("topics", []):
            values = (t.get("topic"), t.get("title")) if isinstance(t, dict) else (str(t),)
            for value in values:
                if value and value not in used:
                    used.append(value)
    recent = used[-500:]

    forced = (os.environ.get("FORCE_TOPIC") or "").strip()
    used_block = "\n".join(f"  - {t}" for t in recent) or "  - (nothing yet)"
    series_block = "\n".join(f"  - {s}" for s in cfg["channel"].get("series", [])) or "  - (general)"
    suggestions = [] if forced else topic_ideas.unused(8) or fetch_suggestions(cfg["channel"]["seeds"])
    suggestions_block = "\n".join(f"  - {s}" for s in suggestions) or "  - (unavailable)"
    prompt = PROMPT.format(
        niche=forced or cfg["channel"]["niche"],
        audience=cfg["channel"]["audience"],
        tone=cfg["channel"]["tone"],
        language=cfg["channel"]["language"],
        series=series_block,
        suggestions_block=suggestions_block,
        used=used_block,
        beats=cfg["script"]["beats"],
        per_beat=cfg["art"]["per_beat"],
        hero=random_hero(),
        target_words=cfg["script"]["target_words"],
        max_title=cfg["script"]["max_title_chars"],
    )
    if forced:
        prompt += f"\nThe topic MUST be exactly this: {forced}\n"

    attempts = int(cfg["opencode"].get("attempts", 3))
    chosen = (cfg["opencode"].get("model") or "").strip()
    models = [chosen]
    if "-free" in chosen:
        models += [m for m in FREE_FALLBACKS if m != chosen]
        attempts = max(attempts, len(models))
    last: list[str] = []
    for attempt in range(1, attempts + 1):
        model = models[(attempt - 1) % len(models)] or None
        if attempt > 1:
            time.sleep(min(2 ** (attempt - 2), 8))
        log(f"asking opencode for a script (attempt {attempt}/{attempts}, model={model or 'default'})")
        raw = ask_opencode(prompt if attempt == 1 else
                           prompt + "\nYour previous answer was rejected because: "
                           + "; ".join(last) + "\nFix it and return JSON only.", cfg, model=model)
        blob = extract_json(raw)
        if not blob:
            last = ["no JSON object found in the output"]
            log("  -> no JSON in output, retrying")
            continue
        try:
            data = json.loads(blob)
        except Exception as exc:  # noqa: BLE001
            last = [f"JSON did not parse: {exc}"]
            log(f"  -> {last[0]}")
            continue

        last = validate(data, cfg, recent)
        if last:
            log("  -> rejected: " + "; ".join(last))
            continue

        data["beats"] = [b for b in data["beats"] if str(b.get("text", "")).strip()]
        if "#shorts" not in data["title"].lower():
            data["title"] = data["title"].rstrip() + " #Shorts"
        data["narration"] = " ".join(b["text"].strip() for b in data["beats"])
        write_json(BUILD / "script.json", data)
        ledger = read_json(STATE, {"topics": []}) or {"topics": []}
        ledger.setdefault("topics", []).append({
            "topic": data["topic"],
            "title": data["title"],
            "recorded_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        })
        ledger["topics"] = ledger["topics"][-600:]
        write_json(STATE, ledger)
        log(f"topic: {data['topic']}")
        log(f"title: {data['title']}")
        log(f"beats: {len(data['beats'])}, words: {len(data['narration'].split())}")
        # Make the title available to later workflow steps.
        summary = os.environ.get("GITHUB_OUTPUT")
        if summary:
            with open(summary, "a", encoding="utf-8") as fh:
                fh.write(f"topic={data['topic']}\n")
                fh.write(f"title={data['title']}\n")
        return

    die("opencode never returned a usable script: " + "; ".join(last))


if __name__ == "__main__":
    main()
