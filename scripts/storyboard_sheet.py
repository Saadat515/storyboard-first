#!/usr/bin/env python3
"""Render a storyboard sheet for approval.

Usage: storyboard_sheet.py <storyboard.json> <output.jpg>

Input is the unified schema (references/input-schema.md,
examples/storyboard.example.json). Panels use the project's real aspect
ratio from format.width/height and stills are centre-cropped to that
framing, so what is approved is what will be produced. Image paths
resolve relative to the input JSON file; a missing image warns on stderr
and the panel says so explicitly instead of going silently blank. A shot
without a text field renders as "no on-screen text", never a crash.

Long lines wrap to the panel width and the label area grows; nothing is
truncated. Persian/Arabic lines are drawn right-to-left, right-aligned,
with a Persian-capable font (Vazirmatn if installed, else Noto
Sans/Naskh Arabic, Tahoma, Arial). Correct letter joining needs Pillow
built with libraqm; without it, use the interactive HTML page for Persian.

Requires Pillow: pip install Pillow
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from storyboard_common import SchemaError, cli_guard, draw_line, load_board, \
    font_for, require_pillow, resolve_image, wrap


def cover_crop(Image, still, panel_w, panel_h):
    scale = max(panel_w / still.width, panel_h / still.height)
    resized = still.resize((max(panel_w, round(still.width * scale)),
                            max(panel_h, round(still.height * scale))))
    x = (resized.width - panel_w) // 2
    y = (resized.height - panel_h) // 2
    return resized.crop((x, y, x + panel_w, y + panel_h))


def shot_label_lines(shot, index):
    dur = ("duration not set" if shot["duration_frames"] is None else
           f"{shot['duration_frames']}f · {shot['duration_seconds']}s "
           f"({shot['start_seconds']}s-{shot['end_seconds']}s)")
    lines = [f"{index + 1}. {shot['name']} [{shot['id']}]  {dur}"]
    if shot["framing"] or shot["camera"]:
        lines.append(f"Framing: {shot['framing'] or '-'} · "
                     f"Camera: {shot['camera'] or '-'}")
    if shot["action"]:
        lines.append(shot["action"])
    lines.append("TEXT: " + shot["text"] if shot["text"]
                 else "no on-screen text")
    if shot["sound"] or shot["source"]:
        lines.append(f"Sound: {shot['sound'] or '-'} · "
                     f"Source: {shot['source'] or '-'}")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render a storyboard sheet (JPG) from a storyboard "
                    "JSON (see references/input-schema.md).")
    parser.add_argument("input", help="storyboard JSON file")
    parser.add_argument("output", help="output JPG file")
    args = parser.parse_args()
    Image, ImageDraw, _ = require_pillow()
    board, warnings, input_dir = load_board(args.input)
    shots = board["shots"]
    if not shots:
        raise SchemaError("input has no shots; add at least one shot")
    fmt = board["format"]
    cols = min(3, len(shots)) or 1
    rows = (len(shots) + cols - 1) // cols
    panel_w, pad, line_h = 400, 12, 24
    panel_h = max(160, min(900, round(panel_w * fmt["height"] / fmt["width"])))

    scratch = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    header = (f"{board['title']}  ·  {fmt['width']}x{fmt['height']} · "
              f"{fmt['fps']} fps · total {board['total_frames']}f · "
              f"{board['total_seconds']}s · board {board['board_id']} "
              f"v{board['version']}")
    title_lines = wrap(scratch, header, cols * panel_w - 48)
    header_h = 16 + len(title_lines) * line_h + 8

    shot_lines = []
    for i, shot in enumerate(shots):
        wrapped = []
        for line in shot_label_lines(shot, i):
            wrapped.extend(wrap(scratch, line, panel_w - 2 * pad))
        shot_lines.append(wrapped)
    row_label_h = []
    for r in range(rows):
        counts = [len(shot_lines[i])
                  for i in range(r * cols, min((r + 1) * cols, len(shots)))]
        row_label_h.append(16 + max(counts, default=0) * line_h + 8)

    img = Image.new("RGB", (cols * panel_w,
                            header_h + sum(panel_h + h for h in row_label_h)),
                    "white")
    draw = ImageDraw.Draw(img)
    y = 16
    for line in title_lines:
        draw_line(draw, 24, cols * panel_w - 24, y, line)
        y += line_h

    row_y = header_h
    for r in range(rows):
        for c in range(cols):
            i = r * cols + c
            if i >= len(shots):
                break
            shot = shots[i]
            x = c * panel_w
            kind, value, warning = resolve_image(shot, input_dir)
            if warning:
                warnings.append(warning)
            placed = False
            if kind == "file":
                try:
                    still = Image.open(value).convert("RGB")
                    img.paste(cover_crop(Image, still, panel_w, panel_h),
                              (x, row_y))
                    placed = True
                except Exception as e:
                    warnings.append(f"shot {shot['id']!r}: could not read "
                                    f"image {shot['image']} ({e}); "
                                    f"placeholder shown.")
                    kind = "missing"
            if not placed:
                draw.rectangle([x + 8, row_y + 8, x + panel_w - 8,
                                row_y + panel_h - 8], outline="black",
                               width=2)
                label = [shot["name"]]
                if kind == "missing":
                    label.append(f"Image not found: {shot['image']}")
                elif kind == "url":
                    label.append("(remote image: see interactive page)")
                ly = row_y + panel_h // 2 - len(label) * line_h // 2
                for text in label:
                    for line in wrap(draw, text, panel_w - 48):
                        draw_line(draw, x + 24, x + panel_w - 24, ly, line)
                        ly += line_h
            kind_label = ("Edit preview" if shot.get("panel_kind") == "preview"
                          else "Source still - look not previewed"
                          if shot.get("panel_kind") == "source"
                          else "No preview")
            draw.rectangle([x + 8, row_y + 8, x + 8 + 8 * len(kind_label),
                            row_y + 34], fill=(0, 0, 0))
            draw.text((x + 14, row_y + 12), kind_label, fill=(255, 255, 255),
                      font=font_for(kind_label, 15))
            ly = row_y + panel_h + 8
            for line in shot_lines[i]:
                draw_line(draw, x + pad, x + panel_w - pad, ly, line)
                ly += line_h
        row_y += panel_h + row_label_h[r]

    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    img.save(args.output, quality=90)
    print(f"wrote {args.output} with {len(shots)} panels, "
          f"size {img.width}x{img.height}")
    return 0


if __name__ == "__main__":
    raise SystemExit(cli_guard(main))
