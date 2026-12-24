#!/usr/bin/env python3
"""Render a storyboard sheet for approval.

Usage: storyboard_sheet.py <storyboard.json> <output.jpg>
Input: {"title": "...", "shots": [{"name": "shot01", "time": "0-5s",
"action": "...", "text": "...", "image": "path/to/still.jpg"}, ...]}
Panels without an image become labelled placeholders.

Long action/text lines wrap to the panel width and the label area grows;
nothing is truncated. Persian/Arabic lines are drawn right-to-left,
right-aligned, with a Persian-capable font (Vazirmatn if installed, else
Noto Sans/Naskh Arabic, else DejaVu). Correct letter joining needs Pillow
built with libraqm; without it, use the interactive HTML page for Persian.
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


def wrap(draw, text, font, max_width):
    """Wrap text to max_width pixels; never drop characters."""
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
        # A single word wider than the panel: split it by characters.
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
    shots = data["shots"]
    cols = min(3, len(shots)) or 1
    rows = (len(shots) + cols - 1) // cols
    panel_w, panel_h, pad = 400, 500, 12
    font = load_font(18)
    line_h = 24

    # Measure first on a scratch canvas so label areas can grow.
    scratch = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    title_lines = wrap(scratch, data.get("title", "Storyboard"), font, cols * panel_w - 48)
    header_h = 16 + len(title_lines) * line_h + 8

    shot_lines = []
    for i, shot in enumerate(shots):
        header = f"{i + 1}. {shot['name']}  {shot.get('time', '')}".strip()
        action = wrap(scratch, shot.get("action", ""), font, panel_w - 2 * pad)
        label = shot["text"] if is_rtl(shot.get("text")) else "TEXT: " + shot["text"]
        text = wrap(scratch, label if shot.get("text") else "no text",
                    font, panel_w - 2 * pad)
        shot_lines.append((wrap(scratch, header, font, panel_w - 2 * pad), action, text))
    row_label_h = []
    for r in range(rows):
        counts = [sum(len(part) for part in shot_lines[i])
                  for i in range(r * cols, min((r + 1) * cols, len(shots)))]
        row_label_h.append(16 + max(counts, default=0) * line_h + 8)

    img = Image.new("RGB", (cols * panel_w,
                            header_h + sum(panel_h + h for h in row_label_h)), "white")
    draw = ImageDraw.Draw(img)
    y = 16
    for line in title_lines:
        draw_line(draw, 24, cols * panel_w - 24, y, line, font)
        y += line_h

    row_y = header_h
    for r in range(rows):
        for c in range(cols):
            i = r * cols + c
            if i >= len(shots):
                break
            shot = shots[i]
            x = c * panel_w
            image_path = shot.get("image")
            if image_path and Path(image_path).exists():
                still = Image.open(image_path).convert("RGB")
                still.thumbnail((panel_w, panel_h))
                img.paste(still, (x + (panel_w - still.width) // 2, row_y))
            else:
                draw.rectangle([x + 8, row_y + 8, x + panel_w - 8, row_y + panel_h - 8],
                               outline="black", width=2)
                for j, line in enumerate(wrap(draw, shot["name"], font, panel_w - 48)):
                    draw_line(draw, x + 24, x + panel_w - 24,
                              row_y + panel_h // 2 + j * line_h, line, font)
            ly = row_y + panel_h + 8
            for part in shot_lines[i]:
                for line in part:
                    draw_line(draw, x + pad, x + panel_w - pad, ly, line, font)
                    ly += line_h
        row_y += panel_h + row_label_h[r]

    img.save(sys.argv[2], quality=90)
    print(f"wrote {sys.argv[2]} with {len(shots)} panels, size {img.width}x{img.height}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
