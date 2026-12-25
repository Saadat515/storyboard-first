#!/usr/bin/env python3
"""Shared input schema, validation and helpers for the storyboard scripts.

One unified input document feeds palette_board.py, storyboard_sheet.py and
storyboard_interactive.py. See references/input-schema.md for the full field
list and examples/storyboard.example.json for a complete sample.

Canonical shape:
{
  "board_id": "bloom-reel",            // stable id of this board
  "version": 2,                        // bump on every revision
  "title": "Bloom reel",
  "format": {"width": 1080, "height": 1920, "fps": 30},
  "palette_directions": [
    {"id": "faithful", "name": "Faithful", "feeling": "...",
     "colors": [{"hex": "#B8CCD3", "share": 28, "role": "base"}]}
  ],
  "shots": [
    {"id": "hook", "name": "Hook", "framing": "close-up",
     "camera": "slow push-in", "action": "...", "text": "...",
     "sound": "...", "source": "generated still",
     "preview_image": "preview/hook.jpg", // rendered planned-edit frame (main panel)
     "source_image": "stills/hook.jpg",  // raw still, secondary reference only
     // legacy "image" still accepted = source_image
     "duration_frames": 75}
  ]
}

Legacy aliases still accepted: "directions" for "palette_directions",
"duration_s"/"seconds"/"frames", and a "time": "0-5s" range. Everything is
normalised to the canonical fields above before use.
"""
import hashlib
import json
import os
import re
from pathlib import Path

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
RTL_RE = re.compile(r"[\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFF]")
SHOT_TEXT_FIELDS = ("framing", "camera", "action", "text", "sound", "source",
                    "image", "preview_image", "source_image")


class SchemaError(ValueError):
    """Input problem with a message a human can act on."""


def slug(text, fallback):
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return s or fallback


def _hash(obj):
    canonical = json.dumps(obj, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def normalise_hex(value, where):
    value = str(value or "").strip()
    if not value.startswith("#"):
        value = "#" + value
    if not HEX_RE.match(value):
        raise SchemaError(
            f"{where}: invalid hex color {value!r} — use #RGB or #RRGGBB, "
            f"for example #B3543F")
    if len(value) == 4:
        value = "#" + "".join(c * 2 for c in value[1:])
    return value.upper()


def _number(value, where):
    try:
        return float(value)
    except (TypeError, ValueError):
        raise SchemaError(f"{where}: expected a number, got {value!r}")


def _normalise_colors(colors, where):
    if not isinstance(colors, list) or not colors:
        raise SchemaError(f"{where}: 'colors' must be a non-empty list")
    out = []
    for i, color in enumerate(colors):
        if not isinstance(color, dict) or "hex" not in color:
            raise SchemaError(
                f"{where}, color {i + 1}: each color needs a 'hex' field")
        share = _number(color.get("share", 0),
                        f"{where}, color {i + 1} 'share'")
        if share < 0:
            raise SchemaError(
                f"{where}, color {i + 1}: share must not be negative")
        out.append({
            "hex": normalise_hex(color["hex"], f"{where}, color {i + 1}"),
            "share": share,
            "role": str(color.get("role", "") or ""),
        })
    total = sum(c["share"] for c in out)
    if total <= 0:  # no shares given: split evenly
        for c in out:
            c["share"] = 100.0 / len(out)
    else:  # normalise whatever was given to exactly 100
        for c in out:
            c["share"] = round(c["share"] / total * 100, 1)
        drift = round(100 - sum(c["share"] for c in out), 1)
        if drift:
            biggest = max(out, key=lambda c: c["share"])
            biggest["share"] = round(biggest["share"] + drift, 1)
    return out


def _normalise_palettes(raw):
    directions = raw.get("palette_directions", raw.get("directions", []))
    if directions is None:
        directions = []
    if not isinstance(directions, list):
        raise SchemaError("'palette_directions' must be a list")
    out, seen = [], set()
    for i, d in enumerate(directions):
        if not isinstance(d, dict):
            raise SchemaError(f"palette direction {i + 1}: must be an object")
        name = str(d.get("name") or f"Direction {i + 1}")
        pid = slug(d.get("id") or name, f"direction-{i + 1}")
        if pid in seen:
            raise SchemaError(f"duplicate palette direction id {pid!r}")
        seen.add(pid)
        entry = {
            "id": pid,
            "name": name,
            "feeling": str(d.get("feeling", "") or ""),
            "colors": _normalise_colors(d.get("colors"),
                                         f"palette direction {name!r}"),
        }
        entry["hash"] = _hash({k: entry[k] for k in
                               ("id", "name", "feeling", "colors")})
        out.append(entry)
    return out


def _normalise_format(raw, warnings):
    fmt = raw.get("format") or {}
    if not isinstance(fmt, dict):
        raise SchemaError("'format' must be an object with width/height/fps")
    width = fmt.get("width", raw.get("width"))
    height = fmt.get("height", raw.get("height"))
    fps = fmt.get("fps", raw.get("fps"))
    aspect = fmt.get("aspect") or raw.get("aspect")
    if (width is None or height is None) and aspect:
        m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*[:/]\s*(\d+(?:\.\d+)?)\s*$",
                      str(aspect))
        if not m:
            raise SchemaError(f"format aspect {aspect!r}: use e.g. '9:16'")
        aw, ah = float(m.group(1)), float(m.group(2))
        scale = 1920 / max(aw, ah)
        width, height = round(aw * scale), round(ah * scale)
    if width is None or height is None:
        warnings.append("format width/height not set; assuming 1080x1920 "
                        "(9:16). Set format.width/height so panels show "
                        "the real framing.")
        width, height = 1080, 1920
    width, height = int(_number(width, "format.width")), \
        int(_number(height, "format.height"))
    if width <= 0 or height <= 0:
        raise SchemaError("format width and height must be positive")
    if fps is None:
        warnings.append("format fps not set; assuming 30.")
        fps = 30
    fps = _number(fps, "format.fps")
    if fps <= 0:
        raise SchemaError("format fps must be positive")
    return {"width": width, "height": height,
            "fps": int(fps) if float(fps).is_integer() else fps}


def _shot_duration(shot, fps, where, warnings):
    frames = shot.get("duration_frames", shot.get("frames"))
    seconds = shot.get("duration_seconds",
                       shot.get("duration_s", shot.get("seconds")))
    if frames is None and seconds is None and shot.get("time"):
        nums = re.findall(r"\d+(?:\.\d+)?", str(shot["time"]))
        if len(nums) >= 2:
            seconds = float(nums[1]) - float(nums[0])
        elif len(nums) == 1:
            seconds = float(nums[0])
    if frames is not None:
        frames = int(round(_number(frames, f"{where} duration_frames")))
        if frames < 0:
            raise SchemaError(f"{where}: duration_frames must not be negative")
        derived = frames / fps
        if seconds is not None and abs(_number(seconds, where) - derived) \
                > 1.5 / fps:
            warnings.append(
                f"{where}: duration_frames ({frames}) and duration_seconds "
                f"({seconds}) disagree at {fps} fps; frames win.")
        return frames, round(derived, 3)
    if seconds is not None:
        seconds = _number(seconds, f"{where} duration_seconds")
        if seconds < 0:
            raise SchemaError(f"{where}: duration must not be negative")
        return int(round(seconds * fps)), round(seconds, 3)
    warnings.append(f"{where}: no duration set (duration_frames or "
                    f"duration_seconds); timing will show as unset.")
    return None, None


def _normalise_shots(raw, fmt, warnings):
    shots = raw.get("shots", [])
    if shots is None:
        shots = []
    if not isinstance(shots, list):
        raise SchemaError("'shots' must be a list")
    out, seen = [], set()
    cursor = 0
    for i, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise SchemaError(f"shot {i + 1}: must be an object")
        name = str(shot.get("name") or shot.get("id") or f"shot{i + 1:02d}")
        sid = slug(shot.get("id") or name, f"shot{i + 1:02d}")
        where = f"shot {sid!r}"
        if sid in seen:
            raise SchemaError(
                f"duplicate shot id {sid!r}: ids must be unique, decisions "
                f"are matched by id")
        seen.add(sid)
        entry = {"id": sid, "name": name}
        for field in SHOT_TEXT_FIELDS:
            entry[field] = str(shot.get(field, "") or "")
        # Preview contract: main panel = rendered planned-edit frame
        # (preview_image); raw still (source_image, legacy alias image)
        # is secondary reference only. "image" stays as the panel image
        # actually shown, for back-compat exports.
        entry["source_image"] = entry["source_image"] or entry["image"]
        entry["image"] = entry["preview_image"] or entry["source_image"]
        entry["panel_kind"] = ("preview" if entry["preview_image"]
                               else "source" if entry["source_image"]
                               else "none")
        frames, seconds = _shot_duration(shot, fmt["fps"], where, warnings)
        entry["duration_frames"] = frames
        entry["duration_seconds"] = seconds
        if frames is not None:
            entry["start_frames"] = cursor
            entry["end_frames"] = cursor + frames
            entry["start_seconds"] = round(cursor / fmt["fps"], 3)
            entry["end_seconds"] = round((cursor + frames) / fmt["fps"], 3)
            cursor += frames
        else:
            entry["start_frames"] = entry["end_frames"] = None
            entry["start_seconds"] = entry["end_seconds"] = None
        entry["hash"] = _hash({"format": fmt, "shot": {
            k: entry[k] for k in ("id", "name", "panel_kind") + SHOT_TEXT_FIELDS +
            ("duration_frames",)}})
        out.append(entry)
    return out, cursor


def normalise_board(raw):
    """Return (board, warnings). Raises SchemaError on unusable input."""
    if not isinstance(raw, dict):
        raise SchemaError("input must be a JSON object (see "
                          "references/input-schema.md)")
    warnings = []
    title = str(raw.get("title") or "Storyboard")
    fmt = _normalise_format(raw, warnings)
    palettes = _normalise_palettes(raw)
    shots, total_frames = _normalise_shots(raw, fmt, warnings)
    board = {
        "board_id": slug(raw.get("board_id") or title, "storyboard"),
        "version": raw.get("version", 1),
        "title": title,
        "format": fmt,
        "palette_directions": palettes,
        "shots": shots,
        "total_frames": total_frames,
        "total_seconds": round(total_frames / fmt["fps"], 3),
    }
    board["board_hash"] = _hash({
        "board_id": board["board_id"], "version": board["version"],
        "title": title, "format": fmt,
        "palettes": [p["hash"] for p in palettes],
        "shots": [s["hash"] for s in shots],
    })
    return board, warnings


def load_board(path):
    """Read + normalise a storyboard JSON file. Returns (board, warnings,
    input_dir). Image paths resolve relative to input_dir, never the cwd."""
    p = Path(path)
    if not p.exists():
        raise SchemaError(f"input file not found: {path}")
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SchemaError(f"{path} is not valid JSON: {e.msg} "
                          f"(line {e.lineno}, column {e.colno})")
    board, warnings = normalise_board(raw)
    return board, warnings, p.resolve().parent


def resolve_image(shot, input_dir):
    """Return (kind, value, warning). kind: 'none' | 'url' | 'file' |
    'missing'. Relative paths resolve against the input JSON's folder."""
    image = (shot.get("image") or "").strip()
    if not image:
        return "none", "", None
    if image.startswith(("http://", "https://", "data:")):
        return "url", image, None
    p = Path(image)
    if not p.is_absolute():
        p = Path(input_dir) / p
    if p.exists():
        return "file", str(p), None
    return "missing", image, (
        f"shot {shot['id']!r}: image not found: {image} "
        f"(looked for {p}). Panel will show an explicit placeholder.")


def require_pillow():
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise SchemaError("Pillow is required for this script: "
                          "pip install Pillow")
    return Image, ImageDraw, ImageFont


# --- fonts / text drawing (shared by palette board and sheet) ------------

_FONT_DIRS = [
    "/usr/share/fonts", "/usr/local/share/fonts",
    os.path.expanduser("~/.fonts"),
    os.path.expanduser("~/.local/share/fonts"),
    "/Library/Fonts", os.path.expanduser("~/Library/Fonts"),
    "C:/Windows/Fonts",
]
_RTL_FONT_PATTERNS = ("Vazirmatn*.ttf", "Vazirmatn*.otf", "*Vazir*.ttf",
                      "NotoSansArabic-Regular*.ttf",
                      "NotoNaskhArabic-Regular*.ttf", "tahoma.ttf",
                      "Tahoma*.ttf", "arial.ttf")
_LATIN_FONT_PATTERNS = ("NotoSans-Regular*.ttf", "DejaVuSans.ttf",
                        "Arial*.ttf", "arial.ttf", "Helvetica*.ttf",
                        "segoeui.ttf")
_font_cache = {}


def _find_font(patterns):
    for pattern in patterns:
        if pattern in _font_cache:
            return _font_cache[pattern]
        found = None
        for directory in _FONT_DIRS:
            base = Path(directory)
            if base.is_dir():
                hits = sorted(base.rglob(pattern))
                # Prefer a Regular weight over Thin/Bold variants.
                hits.sort(key=lambda h: ("Regular" not in h.name, h.name))
                if hits:
                    found = str(hits[0])
                    break
        _font_cache[pattern] = found
        if found:
            return found
    return None


def is_rtl(text):
    return bool(RTL_RE.search(text or ""))


def font_for(text, size=18):
    """Persian/Arabic lines get a Persian-capable font (Vazirmatn first,
    then Noto Arabic, Tahoma, Arial — searched on Linux, macOS and
    Windows font folders); Latin lines get a Latin font, because Arabic
    fonts often lack Latin glyphs."""
    _, _, ImageFont = require_pillow()
    patterns = _RTL_FONT_PATTERNS if is_rtl(text) \
        else _LATIN_FONT_PATTERNS + _RTL_FONT_PATTERNS
    path = _find_font(patterns)
    if path:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()


def wrap(draw, text, max_width):
    """Wrap text to max_width pixels; never drop characters."""
    lines = []
    for paragraph in str(text or "").replace("—", "-").replace("–", "-") \
            .split("\n"):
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
        while draw.textlength(current, font=font) > max_width \
                and len(current) > 1:
            cut = len(current)
            while cut > 1 and draw.textlength(current[:cut], font=font) \
                    > max_width:
                cut -= 1
            lines.append(current[:cut])
            current = current[cut:]
        lines.append(current)
    return lines


def draw_line(draw, x_left, x_right, y, line, fill="black"):
    font = font_for(line)
    if is_rtl(line):
        try:
            draw.text((x_right, y), line, fill=fill, font=font, anchor="ra",
                      direction="rtl", language="fa")
        except Exception:
            draw.text((x_right, y), line, fill=fill, font=font, anchor="ra")
    else:
        draw.text((x_left, y), line, fill=fill, font=font)


def hex_rgb(value):
    value = normalise_hex(value, "color").lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def cli_guard(fn):
    """Run a script main(), turning known input problems into one readable
    line on stderr instead of a traceback."""
    import sys
    try:
        return fn()
    except SchemaError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0
