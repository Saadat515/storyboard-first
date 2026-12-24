#!/usr/bin/env python3
"""Render palette swatch boards for approval.

Usage: palette_board.py <storyboard.json> <output.jpg>

Input is the unified schema (references/input-schema.md,
examples/storyboard.example.json): the same document the interactive
page and the sheet take, reading its "palette_directions". The legacy
{"directions": [...]} shape is still accepted. Color shares are
normalised to 100% and shown with each hex and role; an invalid hex is a
readable error naming the direction and color, not a traceback.

Long names, feelings and roles wrap instead of being cut off, and rows
grow to fit. Persian/Arabic text is drawn right-to-left, right-aligned,
with a Persian-capable font (Vazirmatn if installed, else Noto
Sans/Naskh Arabic, Tahoma, Arial). Correct letter joining needs Pillow
built with libraqm; without it, use the interactive HTML page for Persian.

Requires Pillow: pip install Pillow
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from storyboard_common import SchemaError, cli_guard, draw_line, hex_rgb, \
    load_board, require_pillow, wrap


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render palette swatch boards (JPG) from a storyboard "
                    "JSON (see references/input-schema.md).")
    parser.add_argument("input", help="storyboard JSON file")
    parser.add_argument("output", help="output JPG file")
    args = parser.parse_args()
    Image, ImageDraw, _ = require_pillow()
    board, warnings, _ = load_board(args.input)
    directions = board["palette_directions"]
    if not directions:
        raise SchemaError("input has no palette_directions to render")
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    width, line_h = 1200, 24
    scratch = ImageDraw.Draw(Image.new("RGB", (10, 10)))

    prepared = []
    for direction in directions:
        title = wrap(scratch,
                     f"{direction['name']}: {direction['feeling']}",
                     width - 48)
        widths, roles = [], []
        x = 24
        # Legend labels sit in equal-width columns under the swatch bar,
        # not inside share-proportional widths: a 5% accent swatch is far
        # narrower than its hex/share/role label, which used to run off
        # the right edge and get clipped.
        legend_w = (width - 48) // max(len(direction["colors"]), 1)
        for j, color in enumerate(direction["colors"]):
            if j == len(direction["colors"]) - 1:
                w = width - 24 - x  # last swatch absorbs rounding
            else:
                w = int((width - 48) * color["share"] / 100)
            widths.append(w)
            roles.append(wrap(scratch, color["role"], legend_w - 34))
            x += w
        role_lines = max((len(r) for r in roles), default=0)
        row_h = 16 + len(title) * line_h + 12 + 100 + 10 + line_h + \
            role_lines * line_h + 16
        prepared.append((title, widths, roles, row_h))

    img = Image.new("RGB", (width, sum(p[3] for p in prepared)), "white")
    draw = ImageDraw.Draw(img)
    y = 0
    for direction, (title, widths, roles, row_h) in zip(directions, prepared):
        ty = y + 16
        for line in title:
            draw_line(draw, 24, width - 24, ty, line)
            ty += line_h
        swatch_y = ty + 12
        x = 24
        for color, w in zip(direction["colors"], widths):
            draw.rectangle([x, swatch_y, x + w, swatch_y + 100],
                           fill=hex_rgb(color["hex"]))
            x += w
        legend_w = (width - 48) // max(len(direction["colors"]), 1)
        for j, (color, role) in enumerate(zip(direction["colors"], roles)):
            lx = 24 + j * legend_w
            ly = swatch_y + 110
            draw.rectangle([lx, ly + 3, lx + 16, ly + 19],
                           fill=hex_rgb(color["hex"]), outline="#999999")
            draw_line(draw, lx + 22, lx + legend_w - 6, ly,
                      f"{color['hex']} {color['share']:g}%")
            ry = ly + line_h
            for line in role:
                draw_line(draw, lx + 22, lx + legend_w - 6, ry, line)
                ry += line_h
        y += row_h
    img.save(args.output, quality=92)
    print(f"wrote {args.output}, size {img.width}x{img.height}")
    return 0


if __name__ == "__main__":
    raise SystemExit(cli_guard(main))
