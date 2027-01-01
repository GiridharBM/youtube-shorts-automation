#!/usr/bin/env python3
"""Paint the pictures for each beat with Cloudflare's free Workers AI plan.

Reads the `art` descriptions pick_topic.py asked for and writes
web/data/art/b<beat>_<n>.jpg. The free plan allows about 95 pictures a day and
refuses, rather than bills, beyond that.

This never fails the run: a beat without pictures is drawn by web/src/scenes.js
as before. Needs CF_ACCOUNT_ID and CF_API_TOKEN (permissions: Workers AI Read and Edit).
"""
from __future__ import annotations

import base64
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
import zlib
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import BUILD, ROOT, die, load_config, log, read_json

OUT = ROOT / "web" / "data" / "art"
LOOKS = ROOT.parent / ".opencode/skills/faceless-shorts/styles/painted-story/example/tools/looks.json"
DEPTH, CHECK = LOOKS.parent / "depth.py", LOOKS.parent / "check.py"
FRAME = "Main subject large and well lit in the middle of a tall vertical frame. No text, no letters, no numbers, no watermark."
ANATOMY = "Correct human anatomy: each person has one head, exactly two arms and two hands, five fingers on each hand."
WIDTH, HEIGHT = 752, 1328  # 9:16, just under one megapixel, the billing unit


def jobs(script: dict, cfg: dict) -> list[tuple[str, str]]:
    """[(file stem, full prompt)] for every picture in the script."""
    looks = read_json(LOOKS)
    look = f"{looks.get(cfg['art']['look']) or looks['anime-film']} {FRAME}"
    hero = str(script.get("hero") or "").strip().rstrip(".")
    per = int(cfg["art"]["per_beat"])
    out = []
    for i, beat in enumerate(script["beats"]):
        for j, scene in enumerate((beat.get("art") or [])[:per]):
            who = f" {hero}." if in_scene(hero, scene) else ""
            out.append((f"b{i}_{j}", f"{str(scene).strip().rstrip('.')}.{who} {look}"))
    if hero:
        out.append(("hero", f"{hero}. Waist-up portrait, facing the viewer, plain softly lit background. {look}"))
    return out


def in_scene(hero: str, scene: str) -> bool:
    """True if the scene names the hero (the first word of their description)."""
    name = re.split(r"[ ,]", hero)[0] if hero else ""
    return bool(name) and re.search(rf"\b{re.escape(name)}\b", str(scene), re.I) is not None


def multipart(fields: dict) -> tuple[bytes, str]:
    mark = uuid.uuid4().hex
    body = b""
    for k, v in fields.items():
        extra = '; filename="hero.jpg"\r\nContent-Type: image/jpeg' if isinstance(v, bytes) else ""
        body += f'--{mark}\r\nContent-Disposition: form-data; name="{k}"{extra}\r\n\r\n'.encode()
        body += (v if isinstance(v, bytes) else str(v).encode("utf-8")) + b"\r\n"
    return body + f"--{mark}--\r\n".encode(), f"multipart/form-data; boundary={mark}"


def paint(prompt: str, seed: int, model: str, ref: bytes | None = None, size=(WIDTH, HEIGHT)) -> bytes:
    fields = {"prompt": prompt, "width": size[0], "height": size[1], "seed": seed}
    if ref:
        fields |= {"prompt": f"The same person as in image 0, in a new scene: {prompt}", "input_image_0": ref}
    body, ctype = multipart(fields)
    req = urllib.request.Request(
        f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID'].strip()}/ai/run/{model}",
        data=body,
        headers={"Authorization": f"Bearer {os.environ['CF_API_TOKEN'].strip()}", "Content-Type": ctype},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read())
    img = base64.b64decode((data.get("result") or data)["image"])
    if len(img) < 5000:
        raise ValueError("picture came back empty")
    return img


def main() -> None:
    cfg = load_config()
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    script = read_json(BUILD / "script.json") or {"beats": []}
    todo = jobs(script, cfg)
    if not (os.environ.get("CF_ACCOUNT_ID") and os.environ.get("CF_API_TOKEN")):
        if os.environ.get("REQUIRE_ART") == "true":
            die("CF_ACCOUNT_ID / CF_API_TOKEN are not set, so there are no pictures to publish")
        print("::warning::CF_ACCOUNT_ID / CF_API_TOKEN not set; using drawn scenes instead of pictures")
        return
    # One seed per topic keeps the pictures of a video related.
    seed = zlib.crc32(str(script.get("topic", "")).encode()) % 1_000_000

    hero = str(script.get("hero") or "")
    ref: bytes | None = None
    why = [""]  # the last thing the service said, for the error message

    def wrong(names: list) -> list:
        """The pictures with extra arms or hands, as a free model with eyes sees them."""
        out = subprocess.run([sys.executable, str(CHECK), str(OUT), *names], capture_output=True, text=True, encoding="utf-8").stdout
        log("  " + out.strip().replace("\n", "\n             "))
        return re.findall(r"^BAD (\w+):", out, re.M)

    def one(job: tuple[str, str], extra: int = 0) -> bool:
        name, prompt = job
        portrait = name == "hero"
        use = ref if not portrait and in_scene(hero, prompt) else None
        size = (496, 496) if portrait else (WIDTH, HEIGHT)  # references must stay under 512x512
        for attempt in range(3):
            try:
                (OUT / f"{name}.jpg").write_bytes(paint(prompt, seed + extra + attempt, cfg["art"]["model"], use, size))
                return True
            except urllib.error.HTTPError as exc:
                why[0] = f"HTTP {exc.code} {exc.read()[:200].decode('utf-8', 'replace')}"
                log(f"  {name}: {why[0]}")
                if exc.code in (401, 403, 404):
                    break  # wrong key or model: trying again cannot help
            except Exception as exc:  # noqa: BLE001
                why[0] = str(exc)
                log(f"  {name}: {exc}")
            time.sleep(3 * (attempt + 1))
        return False

    # The hero's portrait comes first: it keeps their face and clothes the same in every scene.
    if todo and todo[-1][0] == "hero":
        if one(todo.pop()):
            ref = (OUT / "hero.jpg").read_bytes()
    with ThreadPoolExecutor(3) as pool:
        done = sum(pool.map(one, todo))
    log(f"painted {done}/{len(todo)} pictures")
    if os.environ.get("REQUIRE_ART") == "true" and done < 0.7 * len(todo):
        die(f"only {done} of {len(todo)} pictures, so nothing is published. Cloudflare said: {why[0]}")
    if done < len(todo):
        print(f"::warning::{len(todo) - done} of {len(todo)} pictures failed ({why[0]}); those moments use what is available")
    # Count arms and hands. Wrong pictures are painted again, twice at most; one that stays wrong is left out.
    bad = wrong([]) if done else []
    for again in (1, 2):
        if bad:
            for name, prompt in [t for t in todo if t[0] in bad][:4]:
                one((name, f"{prompt} {ANATOMY}"), extra=100 * again)
            bad = wrong(bad)
    for name in bad:
        if len(list(OUT.glob(f"{name.split('_')[0]}_?.jpg"))) > 1:
            (OUT / f"{name}.jpg").unlink()
            print(f"::warning::left out {name}: its anatomy stayed wrong after two repaints")
    # Depth lets the camera move through each picture. Without it they are panned, so this may fail safely.
    if done and subprocess.run([sys.executable, str(DEPTH), str(OUT)]).returncode:
        print("::warning::no depth maps; the camera pans the pictures instead")


if __name__ == "__main__":
    main()
