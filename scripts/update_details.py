"""Give published videos and the channel proper descriptions, hashtags and keywords, from scripts/video_details.json.

  python update_details.py           show what would change
  python update_details.py --apply   change it

Only the title, description and tags are touched, and only for the videos listed. Sources in old descriptions are kept.
Everything that was there before is written to details-before.json, so any change can be undone. 50 quota units a video.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://www.googleapis.com/youtube/v3/"
MADE = re.compile(r"Original faceless short made with the faceless-shorts skill\.\s*|Style: [\w-]+\.\s*")


def token() -> str:
    body = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                   "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", body, timeout=30) as resp:
        return json.loads(resp.read())["access_token"]


def call(key: str, path: str, body=None) -> dict:
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None, method="PUT" if body else "GET",
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as resp:
        return json.loads(resp.read())


def describe(old: str, new: dict) -> str:
    """The new text and hashtags, followed by the sources the old description listed."""
    sources = re.search(r"Sources:\s*\n.*?(?=\n\s*#\w|\Z)", MADE.sub("", old), re.S)
    tags = " ".join("#" + t for t in ["Shorts", *new["hashtags"].split(), "facts" if "survival" not in new["tags"] else "survival"])
    return "\n\n".join(filter(None, [new["about"], tags, sources and sources[0].strip()]))[:4900]


def main() -> None:
    apply, want = "--apply" in sys.argv, json.loads((Path(__file__).parent / "video_details.json").read_text(encoding="utf-8"))
    key, before, failed = token(), {"videos": {}}, 0

    me = call(key, "channels?part=snippet,brandingSettings&mine=true")["items"][0]
    brand = me["brandingSettings"]["channel"]
    before["channel"] = {"id": me["id"], **brand}
    print(f"channel {me['snippet']['title']}\n  keywords now: {brand.get('keywords', '(none)')}\n  description now: {brand.get('description', '')[:200] or '(empty)'}")

    ids, found = list(want["videos"]), {}
    for i in range(0, len(ids), 50):
        for item in call(key, "videos?part=snippet&id=" + ",".join(ids[i:i + 50]))["items"]:
            if item["snippet"]["channelId"] == me["id"]:
                found[item["id"]] = item["snippet"]
    for vid, snip in found.items():
        before["videos"][vid] = {k: snip.get(k) for k in ("title", "description", "tags")}
    Path("details-before.json").write_text(json.dumps(before, ensure_ascii=False, indent=1), encoding="utf-8")

    for vid in ids:
        if vid not in found:
            print(f"skip {vid}: not on this channel")
            continue
        snip, new = found[vid], want["videos"][vid]
        keep = {k: snip[k] for k in ("categoryId", "defaultLanguage", "defaultAudioLanguage") if k in snip}
        body = {"id": vid, "snippet": {**keep, "title": new.get("title", snip["title"]), "description": describe(snip["description"], new), "tags": new["tags"]}}
        note = f"{snip['title']!r}" + (f" -> {new['title']!r}" if "title" in new else "")
        if apply:
            try:
                call(key, "videos?part=snippet", body)
            except urllib.error.HTTPError as exc:
                failed += 1
                print(f"::warning::{vid} {note}: HTTP {exc.code} {exc.read()[:300].decode('utf-8', 'replace')}")
                continue
        print(("updated " if apply else "would update ") + f"{vid} {note}, {len(new['tags'])} tags")

    chan = {**brand, "keywords": " ".join(f'"{k}"' if " " in k else k for k in want["channel"]["keywords"])}
    if not brand.get("description", "").strip():
        chan["description"] = want["channel"]["description"]
    if apply:
        call(key, "channels?part=brandingSettings", {"id": me["id"], "brandingSettings": {"channel": chan}})
        now = call(key, "channels?part=brandingSettings&mine=true")["items"][0]["brandingSettings"]["channel"]
        print(f"channel keywords are now: {now.get('keywords')}\nchannel description is now: {now.get('description', '')[:120]}")
    print(f"done, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
