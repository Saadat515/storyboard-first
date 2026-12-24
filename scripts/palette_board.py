#!/usr/bin/env python3
"""Render palette swatch boards for approval.

Usage: palette_board.py <palette.json> <output.jpg>
Input: {"directions": [{"name": "Faithful", "feeling": "...",
"colors": [{"hex": "#B8CCD3", "share": 28, "role": "base"}, ...]}, ...]}

Long names, feelings and roles wrap instead of being cut off, and rows grow
to fit. Persian/Arabic text is drawn right-to-left, right-aligned, with a
Persian-capable font (Vazirmatn if installed, else Noto Sans/Naskh Arabic,
else DejaVu). Correct letter joining needs Pillow built with libraqm;
without it, use the interactive HTML page for Persian.
"""
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RTL_RE = re.compile(r"[\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFF]")
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/vazirmatn/Vazirmatn-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


LATIN_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def load_font(size=18, rtl=True):
    # Arabic fonts often lack Latin glyphs (tofu boxes), so Latin lines
    # get a Latin font and Persian/Arabic lines get the Persian font.
    for path in (FONT_CANDIDATES if rtl else LATIN_CANDIDATES + FONT_CANDIDATES):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def font_for(text, size=18):
    return load_font(size, rtl=is_rtl(text))


def is_rtl(text):
    return bool(RTL_RE.search(text or ""))


def hex_rgb(value: str):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def wrap(draw, text, font, max_width):
    lines = []
    for paragraph in str(text or "").replace("—", "-").replace("–", "-").split("\n"):
        font = font_for(paragraph)
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            trial = current + " " + word
            if draw.textlength(trial, font=font) <= max_width:
                current = trial
            else:
                lines.append(current)
                current = word
        while draw.textlength(current, font=font) > max_width and len(current) > 1:
            cut = len(current)
            while cut > 1 and draw.textlength(current[:cut], font=font) > max_width:
                cut -= 1
            lines.append(current[:cut])
            current = current[cut:]
        lines.append(current)
    return lines


def draw_line(draw, x_left, x_right, y, line, font=None, fill="black"):
    font = font_for(line)
    if is_rtl(line):
        try:
            draw.text((x_right, y), line, fill=fill, font=font, anchor="ra",
                      direction="rtl", language="fa")
        except Exception:
            draw.text((x_right, y), line, fill=fill, font=font, anchor="ra")
    else:
        draw.text((x_left, y), line, fill=fill, font=font)


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    directions = data["directions"]
    width, line_h = 1200, 24
    font = load_font(18)
    scratch = ImageDraw.Draw(Image.new("RGB", (10, 10)))

    prepared = []
    for direction in directions:
        title = wrap(scratch, f"{direction['name']}: {direction.get('feeling', '')}",
                     font, width - 48)
        roles = []
        for color in direction["colors"]:
            w = int((width - 48) * color.get("share", 10) / 100)
            roles.append(wrap(scratch, color.get("role", ""), font, max(w - 12, 40)))
        role_lines = max((len(r) for r in roles), default=0)
        row_h = 16 + len(title) * line_h + 12 + 100 + 10 + line_h + role_lines * line_h + 16
        prepared.append((title, roles, row_h))

    img = Image.new("RGB", (width, sum(p[2] for p in prepared)), "white")
    draw = ImageDraw.Draw(img)
    y = 0
    for direction, (title, roles, row_h) in zip(directions, prepared):
        ty = y + 16
        for line in title:
            draw_line(draw, 24, width - 24, ty, line, font)
            ty += line_h
        swatch_y = ty + 12
        x = 24
        for color, role in zip(direction["colors"], roles):
            w = int((width - 48) * color.get("share", 10) / 100)
            draw.rectangle([x, swatch_y, x + w, swatch_y + 100], fill=hex_rgb(color["hex"]))
            draw.text((x + 6, swatch_y + 110), color["hex"], fill="black", font=font_for(color["hex"]))
            ry = swatch_y + 110 + line_h
            for line in role:
                draw_line(draw, x + 6, x + w - 6, ry, line, font)
                ry += line_h
            x += w
        y += row_h
    img.save(sys.argv[2], quality=92)
    print(f"wrote {sys.argv[2]}, size {img.width}x{img.height}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
