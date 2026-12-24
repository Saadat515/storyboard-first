#!/usr/bin/env python3
"""Measure motion timing in a reference video by frame differencing.

Usage: motion_measure.py <video> [--fps 10] [--json]

Samples the video as small grayscale frames with ffmpeg, diffs consecutive
frames, and estimates:
- cut points (single-frame diff spikes),
- motion segments (where movement starts and stops),
- the approximate easing shape of each segment from its velocity profile
  (ease-in, ease-out, ease-in-out, linear, or abrupt).

This measures *when* and *how fast* pixels move, not what moves. Camera
moves, grain and compression noise all register as motion, so treat the
numbers as timing evidence to check against the frames, not as truth.
"""
import argparse
import json
import statistics
import subprocess
import sys

W, H = 160, 90


def probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", path],
        capture_output=True, text=True)
    try:
        return float(json.loads(out.stdout)["format"]["duration"])
    except Exception:
        return None


def sample_frames(path, fps):
    cmd = ["ffmpeg", "-v", "error", "-i", path,
           "-vf", f"fps={fps},scale={W}:{H},format=gray",
           "-f", "rawvideo", "-"]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        sys.exit(f"ffmpeg failed: {proc.stderr.decode(errors='replace')[:400]}")
    size = W * H
    raw = proc.stdout
    return [raw[i:i + size] for i in range(0, len(raw) - size + 1, size)]


def diffs(frames):
    """Mean absolute pixel change per step, 0..1."""
    values = []
    for a, b in zip(frames, frames[1:]):
        total = 0
        for x, y in zip(a, b):
            total += abs(x - y)
        values.append(total / (W * H * 255))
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
    frames = sample_frames(path, fps)
    if len(frames) < 3:
        sys.exit("video too short to measure")
    raw = diffs(frames)
    vel = smooth(raw)
    duration = probe_duration(path) or len(frames) / fps

    median = statistics.median(raw)
    # A cut replaces most of the frame in one step.
    cut_floor = max(0.18, median * 8)
    cuts = [round((i + 1) / fps, 2) for i, v in enumerate(raw) if v >= cut_floor]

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
    # Merge segments split by a brief dip, drop sub-0.2s blips.
    merged = []
    for seg in segments:
        if merged and seg[0] - merged[-1][1] <= max(1, round(fps * 0.3)):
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
