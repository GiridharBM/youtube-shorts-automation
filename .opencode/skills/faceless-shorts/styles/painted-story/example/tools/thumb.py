"""Make the cover: the opening picture, brighter, with two or three huge words.

  python thumb.py <picture.jpg> "THREE BIG WORDS" <out.jpg>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

W, H = 1080, 1920
FONT = Path(__file__).resolve().parents[1] / "fonts/Inter-Black.otf"


def main() -> None:
    src, words, out = sys.argv[1], " ".join(sys.argv[2].upper().replace("*", "").split()[:4]), sys.argv[3]
    im = Image.open(src).convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    im = im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width - W) // 2 + W, (im.height - H) // 2 + H))
    im = ImageEnhance.Contrast(ImageEnhance.Color(ImageEnhance.Brightness(im).enhance(1.12)).enhance(1.25)).enhance(1.08)
    shade = Image.new("L", (1, H))
    for y in range(H):    # dark band behind the words, which sit low but above the Shorts buttons
        shade.putpixel((0, y), int(170 * max(0, 1 - abs(y - 1270) / 430)))
    im.paste(Image.new("RGB", (W, H), "black"), (0, 0), shade.resize((W, H)))
    draw = ImageDraw.Draw(im)
    parts = words.split()
    splits = [(" ".join(parts[:k]), " ".join(parts[k:])) for k in range(1, len(parts))]
    rows = [words] if len(words) <= 7 or not splits else list(min(splits, key=lambda r: abs(len(r[0]) - len(r[1]))))
    size = 300
    while max(draw.textlength(r, font=ImageFont.truetype(str(FONT), size)) for r in rows) > W - 110:
        size -= 6
    font = ImageFont.truetype(str(FONT), size)
    y = 1270 - len(rows) * size * 1.02 / 2
    for i, r in enumerate(rows):
        x = (W - draw.textlength(r, font=font)) / 2
        draw.text((x, y), r, font=font, fill="#ffffff" if i < len(rows) - 1 else "#ffd21f", stroke_width=max(8, size // 14), stroke_fill="#0b0d12")
        y += size * 1.02
    im.save(out, quality=90, optimize=True)
    print(f"cover {out}: {words}")


if __name__ == "__main__":
    main()
