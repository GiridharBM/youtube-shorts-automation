"""Look at every painted picture for extra arms, hands or heads. Prints the names of the bad ones.

  python check.py <folder> [name ...]     e.g.  BAD line_03: four hands and four arms on one boy

A free OpenCode model with eyes does the looking, six numbered pictures to a sheet. In a test with 12 pictures it found
all 3 wrong ones and raised no false alarm. If it cannot answer, the pictures are used unchecked.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

MODEL = os.environ.get("CHECK_MODEL") or "opencode/deepseek-v4.1-flash-free"
ASK = ("The attached picture is a sheet of {n} numbered illustrations. Check the anatomy of every person, one illustration at a "
       "time. Trace each hand back to its arm and shoulder and count: a person has at most 2 arms and 2 hands (fewer may be "
       "visible), one head, and no second thumb or detached hand. Then reply with one line per illustration, nothing else, in "
       "the form  NUMBER: hands=COUNT arms=COUNT OK  or  NUMBER: hands=COUNT arms=COUNT BAD reason")


def sheet(paths: list, out: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont
    font = next((ImageFont.truetype(str(f), 60) for f in (Path(__file__).resolve().parents[1] / "fonts").glob("*.otf")), None)
    page = Image.new("RGB", (3 * 512, (len(paths) + 2) // 3 * 904), "black")
    draw = ImageDraw.Draw(page)
    for i, p in enumerate(paths):
        x, y = i % 3 * 512, i // 3 * 904
        page.paste(Image.open(p).convert("RGB").resize((508, 900)), (x, y))
        draw.rectangle((x, y, x + 70, y + 70), fill="black")
        draw.text((x + 16, y + 2), str(i + 1), font=font, fill="white")
    page.save(out, quality=88)


def look(paths: list) -> dict:
    """{path: reason} for the bad pictures of one sheet."""
    exe = shutil.which("opencode")
    if not exe:
        raise RuntimeError("opencode is not installed")
    # OpenCode can leave a helper running for a moment, so the answer goes to a file (a pipe would wait for the helper).
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        sheet(paths, Path(tmp) / "sheet.jpg")
        (Path(tmp) / "opencode.json").write_text(json.dumps({"$schema": "https://opencode.ai/config.json", "websearch": False,
            "permission": {"bash": "deny", "edit": "deny", "webfetch": "deny", "websearch": "deny"}}))
        answer = Path(tmp) / "answer.txt"
        with answer.open("w", encoding="utf-8") as fh:
            try:
                subprocess.run([exe, "run", "--model", MODEL, ASK.format(n=len(paths)), "-f", "sheet.jpg"], cwd=tmp, stdout=fh,
                               stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=240,
                               env={**os.environ, "NO_COLOR": "1", "CI": "1"})
            except subprocess.TimeoutExpired:
                pass  # the answer may be complete all the same
        out = answer.read_text(encoding="utf-8", errors="replace")
    rows = re.findall(r"^\W*(\d+)\W*:\s*hands\s*=\s*(\d+)\s+arms\s*=\s*(\d+)\s+(OK|BAD)\b[ :,-]*(.*)$", out, re.M)
    if len(rows) < len(paths):
        raise RuntimeError("no clear answer: " + out.strip()[-120:].replace("\n", " "))
    return {paths[int(n) - 1]: why.strip() or "wrong anatomy" for n, _, _, verdict, why in rows
            if verdict == "BAD" and 1 <= int(n) <= len(paths)}


def main() -> None:
    folder, names = Path(sys.argv[1]), set(sys.argv[2:])
    paths = [p for p in sorted(folder.glob("*.jpg")) if not p.stem.endswith("_depth") and p.stem != "hero" and (not names or p.stem in names)]

    def part(group: list) -> str:
        for last in (False, True):
            try:
                return "".join(f"BAD {p.stem}: {why}\n" for p, why in look(group).items())
            except Exception as exc:  # noqa: BLE001
                if not last:
                    continue
                return f"UNCHECKED {' '.join(p.stem for p in group)}: {str(exc)[:160]}\n"

    with ThreadPoolExecutor(2) as pool:
        print("".join(pool.map(part, [paths[i:i + 6] for i in range(0, len(paths), 6)])), end="")
    print(f"looked at {len(paths)} pictures")


if __name__ == "__main__":
    main()
