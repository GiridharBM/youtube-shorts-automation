#!/usr/bin/env python3
"""Resumable upload of a long kids animation to YouTube via the Data API v3.

Copied from shorts-factory/scripts/upload.py with two changes: no 180 s Shorts
limit, and the upload is declared made-for-kids. Auth uses the same user OAuth
refresh token held in GitHub secrets.

Output: build/upload.json, and an appended entry in state/used_topics.json
"""
from __future__ import annotations

import datetime as dt
import os
import pathlib
import random
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import (BUILD, STATE, die, ffprobe_duration, load_config, log,
                    read_json, write_json)

SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]
RETRYABLE = {500, 502, 503, 504}


def service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    cid = os.environ.get("YT_CLIENT_ID")
    secret = os.environ.get("YT_CLIENT_SECRET")
    refresh = os.environ.get("YT_REFRESH_TOKEN")
    missing = [n for n, v in
               (("YT_CLIENT_ID", cid), ("YT_CLIENT_SECRET", secret),
                ("YT_REFRESH_TOKEN", refresh)) if not v]
    if missing:
        die("missing secret(s): " + ", ".join(missing))

    creds = Credentials(
        token=None, refresh_token=refresh, client_id=cid, client_secret=secret,
        token_uri="https://oauth2.googleapis.com/token", scopes=SCOPES,
    )
    try:
        creds.refresh(Request())
    except Exception as exc:  # noqa: BLE001
        die(f"could not refresh the YouTube token: {exc}")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def body(script: dict, cfg: dict) -> dict:
    desc = str(script.get("description", "")).strip()
    tags = [str(t)[:30] for t in (script.get("tags") or [])][:15]
    return {
        "snippet": {
            "title": str(script["title"])[:100],
            "description": desc[:4900],
            "tags": tags,
            "categoryId": str(cfg["youtube"]["category_id"]),
            "defaultLanguage": cfg["channel"]["language"],
            "defaultAudioLanguage": cfg["channel"]["language"],
        },
        "status": {
            "privacyStatus": cfg["youtube"]["privacy"],
            "selfDeclaredMadeForKids": True,
            "madeForKids": True,
        },
    }


def upload(yt, video: pathlib.Path, payload: dict) -> str:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    media = MediaFileUpload(str(video), chunksize=4 * 1024 * 1024,
                            resumable=True, mimetype="video/mp4")
    request = yt.videos().insert(part="snippet,status", body=payload, media_body=media)
    response, errors = None, 0
    while response is None:
        try:
            status, response = request.next_chunk()
            if status:
                log(f"  uploading… {int(status.progress() * 100)}%")
        except HttpError as exc:
            if exc.resp.status in RETRYABLE:
                errors += 1
                if errors > 6:
                    die(f"gave up after {errors} retryable errors: {exc}")
                time.sleep(min(60, 2 ** errors) + random.random())
                continue
            die(f"upload failed: {exc}")
        except (ConnectionError, OSError) as exc:
            errors += 1
            if errors > 6:
                die(f"network kept failing: {exc}")
            time.sleep(min(60, 2 ** errors))
    return response["id"]


def main() -> None:
    cfg = load_config()
    video = BUILD / "final.mp4"
    if not video.exists():
        die("build/final.mp4 missing — run render.py first")
    script = read_json(BUILD / "script.json") or die("build/script.json missing")

    dur = ffprobe_duration(video)
    if dur < 300:
        die(f"video is only {dur:.1f}s; this workflow makes 10-15 min videos")
    if os.environ.get("DRY_RUN", "").strip().lower() in ("1", "true", "yes"):
        log(f"DRY_RUN set — not uploading. Would publish {script['title']!r} "
            f"as {cfg['youtube']['privacy']} ({dur:.1f}s)")
        return

    payload = body(script, cfg)
    log(f"uploading {video.name} ({video.stat().st_size / 1e6:.1f} MB, {dur:.1f}s) "
        f"as {payload['status']['privacyStatus']}, made-for-kids")
    video_id = upload(service(), video, payload)
    url = f"https://www.youtube.com/watch?v={video_id}"
    log(f"published: {url}")

    write_json(BUILD / "upload.json", {
        "video_id": video_id, "url": url,
        "title": payload["snippet"]["title"],
        "privacy": payload["status"]["privacyStatus"],
        "made_for_kids": True,
        "duration": round(dur, 2),
    })

    ledger = read_json(STATE, {"topics": []}) or {"topics": []}
    ledger.setdefault("topics", []).append({
        "topic": script.get("topic", ""), "title": payload["snippet"]["title"],
        "video_id": video_id, "url": url,
        "published_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    })
    write_json(STATE, ledger)

    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(f"video_id={video_id}\nurl={url}\n")


if __name__ == "__main__":
    main()
