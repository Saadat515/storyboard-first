#!/usr/bin/env python3
"""Render palette swatch boards for approval.

Usage: palette_board.py <palette.json> <output.jpg>
Input: {"directions": [{"name": "Faithful", "feeling": "...",
"colors": [{"hex": "#B8CCD3", "share": 28, "role": "base"}, ...]}, ...]}
"""
import json
import sys

from PIL import Image, ImageDraw


def hex_rgb(value: str):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    data = json.load(open(sys.argv[1]))
    directions = data["directions"]
    row_h, width = 220, 1200
    img = Image.new("RGB", (width, row_h * len(directions)), "white")
    draw = ImageDraw.Draw(img)
    for row, direction in enumerate(directions):
        y = row * row_h
        draw.text((24, y + 16), f"{direction['name']}: {direction.get('feeling', '')}",
                  fill="black")
        x = 24
        for color in direction["colors"]:
            w = int((width - 48) * color.get("share", 10) / 100)
            draw.rectangle([x, y + 56, x + w, y + 156], fill=hex_rgb(color["hex"]))
            draw.text((x + 6, y + 166), color["hex"], fill="black")
            draw.text((x + 6, y + 186), color.get("role", ""), fill="black")
            x += w
    img.save(sys.argv[2], quality=92)
    print(f"wrote {sys.argv[2]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
