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
import shutil
import sys
import time
import urllib.error
import urllib.request
import uuid
import zlib
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import BUILD, ROOT, load_config, log, read_json

OUT = ROOT / "web" / "data" / "art"
WIDTH, HEIGHT = 752, 1328  # 9:16, just under one megapixel, the billing unit


def jobs(script: dict, cfg: dict) -> list[tuple[str, str]]:
    """[(file stem, full prompt)] for every picture in the script."""
    look = " ".join(str(cfg["art"]["look"]).split())
    per = int(cfg["art"]["per_beat"])
    out = []
    for i, beat in enumerate(script["beats"]):
        for j, scene in enumerate((beat.get("art") or [])[:per]):
            out.append((f"b{i}_{j}", f"{str(scene).strip().rstrip('.')}. {look}"))
    return out


def multipart(fields: dict) -> tuple[bytes, str]:
    mark = uuid.uuid4().hex
    body = "".join(f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
                   for k, v in fields.items()) + f"--{mark}--\r\n"
    return body.encode("utf-8"), f"multipart/form-data; boundary={mark}"


def paint(prompt: str, seed: int, model: str) -> bytes:
    body, ctype = multipart({"prompt": prompt, "width": WIDTH, "height": HEIGHT, "seed": seed})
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
        print("::warning::CF_ACCOUNT_ID / CF_API_TOKEN not set; using drawn scenes instead of pictures")
        return
    # One seed per topic keeps the pictures of a video related.
    seed = zlib.crc32(str(script.get("topic", "")).encode()) % 1_000_000

    def one(job: tuple[str, str]) -> bool:
        name, prompt = job
        for attempt in range(3):
            try:
                (OUT / f"{name}.jpg").write_bytes(paint(prompt, seed + attempt, cfg["art"]["model"]))
                return True
            except urllib.error.HTTPError as exc:
                log(f"  {name}: HTTP {exc.code} {exc.read()[:200]!r}")
                if exc.code in (401, 403, 404):
                    break  # wrong key or model: trying again cannot help
            except Exception as exc:  # noqa: BLE001
                log(f"  {name}: {exc}")
            time.sleep(3 * (attempt + 1))
        return False

    with ThreadPoolExecutor(3) as pool:
        done = sum(pool.map(one, todo))
    log(f"painted {done}/{len(todo)} pictures")
    if done < len(todo):
        print(f"::warning::{len(todo) - done} of {len(todo)} pictures failed; those moments use what is available")


if __name__ == "__main__":
    main()
