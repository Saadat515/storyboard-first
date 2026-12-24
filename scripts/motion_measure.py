#!/usr/bin/env python3
"""Measure motion timing in a reference video by frame differencing.

Usage: motion_measure.py <video> [--fps 10] [--json]

Requires ffmpeg and ffprobe on PATH.

Samples the video as small grayscale frames with ffmpeg (aspect ratio
preserved: a vertical video is sampled as a vertical frame, never stretched
into a horizontal box), diffs consecutive
frames, and estimates:
- cut points (single-frame diff spikes; the cut jump itself is excluded
  from motion segments and easing, so a cut never reads as fast motion),
- motion segments (where movement starts and stops),
- the approximate easing shape of each segment from its velocity profile
  (ease-in, ease-out, ease-in-out, linear, or abrupt).

This measures *when* and *how fast* pixels move, not what moves. Camera
moves, grain and compression noise all register as motion, so treat the
numbers as timing evidence to check against the frames, not as truth.
"""
import argparse
import json
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

MAX_SIDE = 160


def fail(message):
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(2)


def probe(path):
    """Return (duration_s, width, height); any may be None."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-show_entries",
         "format=duration", "-of", "json", path],
        capture_output=True, text=True)
    try:
        data = json.loads(out.stdout)
        stream = (data.get("streams") or [{}])[0]
        return (float(data["format"]["duration"]),
                int(stream["width"]), int(stream["height"]))
    except Exception:
        return None, None, None


def sample_size(width, height):
    """Fit inside MAX_SIDE x MAX_SIDE preserving aspect; even dimensions."""
    if not width or not height:
        return MAX_SIDE, 90
    scale = MAX_SIDE / max(width, height)
    w = max(2, int(round(width * scale)) // 2 * 2)
    h = max(2, int(round(height * scale)) // 2 * 2)
    return w, h


def sample_frames(path, fps, width, height):
    cmd = ["ffmpeg", "-v", "error", "-i", path,
           "-vf", f"fps={fps},scale={width}:{height},format=gray",
           "-f", "rawvideo", "-"]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        fail("ffmpeg could not read this video: " +
             proc.stderr.decode(errors="replace").strip()[:400])
    size = width * height
    raw = proc.stdout
    return [raw[i:i + size] for i in range(0, len(raw) - size + 1, size)]


def diffs(frames, width, height):
    """Mean absolute pixel change per step, 0..1."""
    values = []
    for a, b in zip(frames, frames[1:]):
        total = 0
        for x, y in zip(a, b):
            total += abs(x - y)
        values.append(total / (width * height * 255))
    return values


def smooth(values, window=3):
    if len(values) < window:
        return values
    out = []
    for i in range(len(values)):
        lo = max(0, i - window // 2)
        hi = min(len(values), i + window // 2 + 1)
        out.append(sum(values[lo:hi]) / (hi - lo))
    return out


def classify_easing(profile):
    """profile: smoothed velocities across one motion segment."""
    if len(profile) < 3:
        return "abrupt (too short to read)"
    peak = max(profile)
    if peak <= 0:
        return "still"
    third = max(1, len(profile) // 3)
    head = sum(profile[:third]) / third / peak
    tail = sum(profile[-third:]) / third / peak
    peak_at = profile.index(peak) / max(1, len(profile) - 1)
    if head < 0.45 and tail < 0.45:
        return "ease-in-out (slow-fast-slow)"
    if head < 0.45 and tail >= 0.7:
        return "ease-in (accelerating, no settle measured)"
    if head >= 0.7 and tail < 0.45:
        return "ease-out (fast start, settling)"
    if head >= 0.7 and tail >= 0.7:
        return "linear / constant velocity"
    return f"mixed (peak at {peak_at:.0%} of the move)"


def analyse(path, fps):
    if not Path(path).exists():
        fail(f"video file not found: {path}")
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            fail(f"{tool} is required but not on PATH; install ffmpeg")
    duration, src_w, src_h = probe(path)
    width, height = sample_size(src_w, src_h)
    frames = sample_frames(path, fps, width, height)
    if len(frames) < 3:
        fail("video too short to measure (fewer than 3 sampled frames)")
    raw = diffs(frames, width, height)
    duration = duration or len(frames) / fps

    median = statistics.median(raw)
    # A cut replaces most of the frame in one step.
    cut_floor = max(0.18, median * 8)
    cut_steps = {i for i, v in enumerate(raw) if v >= cut_floor}
    cuts = [round((i + 1) / fps, 2) for i in sorted(cut_steps)]
    # The cut jump is not motion: zero it before smoothing so its spike
    # cannot leak into neighbouring steps, segments or easing labels.
    motion_raw = [0.0 if i in cut_steps else v for i, v in enumerate(raw)]
    vel = smooth(motion_raw)

    # Motion threshold relative to the clip's own peak. A median-based
    # floor fails on clips that move most of the time (their median is
    # already motion), so the floor stays near the noise level.
    peak = max(vel) if vel else 0
    threshold = max(0.002, peak * 0.12)
    segments = []
    start = None
    for i, v in enumerate(vel):
        moving = v >= threshold
        if moving and start is None:
            start = i
        if not moving and start is not None:
            segments.append((start, i))
            start = None
    if start is not None:
        segments.append((start, len(vel)))
    # Merge segments split by a brief dip (never across a cut), drop
    # sub-0.2s blips.
    merged = []
    for seg in segments:
        crosses_cut = any(merged and merged[-1][1] <= c < seg[0]
                          for c in cut_steps)
        if merged and not crosses_cut and \
                seg[0] - merged[-1][1] <= max(1, round(fps * 0.3)):
            merged[-1] = (merged[-1][0], seg[1])
        else:
            merged.append(seg)
    segments = [s for s in merged if (s[1] - s[0]) / fps >= 0.2]

    result_segments = []
    for a, b in segments:
        profile = vel[a:b]
        result_segments.append({
            "start_s": round(a / fps, 2),
            "end_s": round(b / fps, 2),
            "duration_s": round((b - a) / fps, 2),
            "peak_velocity": round(max(profile), 4) if profile else 0,
            "easing": classify_easing(profile),
        })

    return {
        "video": path,
        "duration_s": round(duration, 2),
        "sample_fps": fps,
        "frames_sampled": len(frames),
        "source_size": [src_w, src_h] if src_w else None,
        "sampled_frame_size": [width, height],
        "median_frame_diff": round(median, 4),
        "motion_threshold": round(threshold, 4),
        "cuts_s": cuts,
        "motion_segments": result_segments,
        "velocity_profile": [round(v, 4) for v in vel],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video")
    parser.add_argument("--fps", type=float, default=10,
                        help="sampling rate (default 10; raise for short moves)")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args()
    if args.fps <= 0:
        parser.error("--fps must be positive")

    result = analyse(args.video, args.fps)
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    print(f"{result['video']}: {result['duration_s']}s, sampled at {args.fps} fps "
          f"({result['frames_sampled']} frames)")
    print(f"cuts at: {result['cuts_s'] or 'none detected'}")
    if not result["motion_segments"]:
        print("motion segments: none above threshold")
    for seg in result["motion_segments"]:
        print(f"motion {seg['start_s']:.2f}s -> {seg['end_s']:.2f}s "
              f"({seg['duration_s']:.2f}s)  easing: {seg['easing']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
