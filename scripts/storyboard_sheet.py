#!/usr/bin/env python3
"""Render a storyboard sheet for approval.

Usage: storyboard_sheet.py <storyboard.json> <output.jpg>
Input: {"title": "...", "shots": [{"name": "shot01", "time": "0-5s",
"action": "...", "text": "...", "image": "path/to/still.jpg"}, ...]}
Panels without an image become labelled placeholders.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    data = json.load(open(sys.argv[1]))
    shots = data["shots"]
    cols = min(3, len(shots))
    rows = (len(shots) + cols - 1) // cols
    panel_w, panel_h, label_h = 400, 500, 110
    img = Image.new("RGB", (cols * panel_w, rows * (panel_h + label_h) + 60), "white")
    draw = ImageDraw.Draw(img)
    draw.text((24, 20), data.get("title", "Storyboard"), fill="black")
    for i, shot in enumerate(shots):
        x = (i % cols) * panel_w
        y = 60 + (i // cols) * (panel_h + label_h)
        image_path = shot.get("image")
        if image_path and Path(image_path).exists():
            still = Image.open(image_path).convert("RGB")
            still.thumbnail((panel_w, panel_h))
            img.paste(still, (x + (panel_w - still.width) // 2, y))
        else:
            draw.rectangle([x + 8, y + 8, x + panel_w - 8, y + panel_h - 8],
                           outline="black", width=2)
            draw.text((x + 24, y + panel_h // 2), shot["name"], fill="black")
        draw.text((x + 12, y + panel_h + 8),
                  f"{i + 1}. {shot['name']}  {shot.get('time', '')}", fill="black")
        draw.text((x + 12, y + panel_h + 34), shot.get("action", "")[:52], fill="black")
        draw.text((x + 12, y + panel_h + 60),
                  ("TEXT: " + shot["text"])[:52] if shot.get("text") else "no text",
                  fill="black")
    img.save(sys.argv[2], quality=90)
    print(f"wrote {sys.argv[2]} with {len(shots)} panels")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
