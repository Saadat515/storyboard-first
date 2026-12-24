#!/usr/bin/env python3
"""Golden tests for the storyboard scripts.

Run: python3 tests/test_storyboard.py   (from the skill folder)
Uses examples/storyboard.example.json as the golden input and checks the
approval contract: schema normalisation, readable errors, missing-image
warnings, real aspect ratio, full contract on the page, two approval
paths, stale-decision invalidation, escaping, and motion measurement
(cut excluded, vertical video not stretched).
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
EXAMPLE = ROOT / "examples" / "storyboard.example.json"
sys.path.insert(0, str(SCRIPTS))
from storyboard_common import SchemaError, load_board, normalise_board  # noqa: E402


def run(script, *args, cwd=None):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *args],
                          capture_output=True, text=True, cwd=cwd)


class SchemaTests(unittest.TestCase):
    def test_golden_example_normalises(self):
        board, warnings, _ = load_board(EXAMPLE)
        self.assertEqual(warnings, [])
        self.assertEqual(board["board_id"], "bloom-reel")
        self.assertEqual(board["format"],
                         {"width": 1080, "height": 1350, "fps": 30})
        self.assertEqual(board["total_frames"], 60 + 90 + 90 + 75)
        self.assertEqual(board["shots"][2]["duration_frames"], 90)
        self.assertEqual(board["shots"][1]["start_seconds"], 2.0)
        for d in board["palette_directions"]:
            self.assertAlmostEqual(sum(c["share"] for c in d["colors"]), 100)

    def test_shares_normalised_and_hex_expanded(self):
        board, _ = normalise_board({"palette_directions": [
            {"name": "X", "colors": [{"hex": "#abc", "share": 1},
                                     {"hex": "#112233", "share": 3}]}],
            "shots": [{"id": "a", "duration_frames": 30}]})
        colors = board["palette_directions"][0]["colors"]
        self.assertEqual(colors[0]["hex"], "#AABBCC")
        self.assertEqual([c["share"] for c in colors], [25.0, 75.0])

    def test_invalid_hex_is_readable_error(self):
        with self.assertRaises(SchemaError) as ctx:
            normalise_board({"palette_directions": [
                {"name": "Bad", "colors": [{"hex": "#ZZZZZZ"}]}]})
        self.assertIn("invalid hex", str(ctx.exception))
        self.assertIn("Bad", str(ctx.exception))

    def test_duplicate_shot_id_rejected(self):
        with self.assertRaises(SchemaError):
            normalise_board({"shots": [{"id": "a"}, {"id": "a"}]})

    def test_changed_shot_changes_its_hash_only(self):
        base = json.loads(EXAMPLE.read_text())
        board1, _ = normalise_board(base)
        base["shots"][0]["action"] = "Something else entirely"
        base["version"] = 2
        board2, _ = normalise_board(base)
        self.assertNotEqual(board1["board_hash"], board2["board_hash"])
        self.assertNotEqual(board1["shots"][0]["hash"],
                            board2["shots"][0]["hash"])
        self.assertEqual(board1["shots"][1]["hash"],
                         board2["shots"][1]["hash"])


class ScriptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_help_everywhere(self):
        for script in ("palette_board.py", "storyboard_sheet.py",
                       "storyboard_interactive.py", "motion_measure.py"):
            out = run(script, "--help")
            self.assertEqual(out.returncode, 0, script)
            self.assertIn("usage:", out.stdout)

    def test_all_three_scripts_take_the_same_input(self):
        for script, name in (("palette_board.py", "palette.jpg"),
                             ("storyboard_sheet.py", "sheet.jpg"),
                             ("storyboard_interactive.py", "board.html")):
            out = run(script, str(EXAMPLE), str(self.tmp / name),
                      cwd="/")  # cwd must not matter
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertTrue((self.tmp / name).stat().st_size > 0)

    def test_interactive_page_contract(self):
        page = self.tmp / "board.html"
        out = run("storyboard_interactive.py", str(EXAMPLE), str(page))
        self.assertEqual(out.returncode, 0, out.stderr)
        html = page.read_text(encoding="utf-8")
        self.assertIn("--panel-aspect:1080 / 1350", html)  # real format
        self.assertNotIn("aspect-ratio:4/5", html)
        for needle in ("Framing", "Camera", "Sound", "Source", "Duration",
                       "frames", "fps", "total",
                       "Lock storyboard — start production",
                       "Send changes for review",
                       "Do NOT start production",
                       "Rejected palette directions",
                       "On-screen text",
                       "storyboard-decisions:' + data.board_id",
                       "s.shot_hash !== shot.hash",
                       "Copy failed",
                       "fonts.googleapis.com/css2?family=Vazirmatn"):
            self.assertIn(needle, html)

    def test_missing_image_warns_and_resolves_relative_to_input(self):
        data = json.loads(EXAMPLE.read_text())
        data["shots"][0]["image"] = "stills/nope.jpg"
        src = self.tmp / "board.json"
        src.write_text(json.dumps(data))
        for script, name in (("storyboard_interactive.py", "b.html"),
                             ("storyboard_sheet.py", "s.jpg")):
            out = run(script, str(src), str(self.tmp / name), cwd="/")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("image not found", out.stderr)
            self.assertIn("stills/nope.jpg", out.stderr)
        html = (self.tmp / "b.html").read_text(encoding="utf-8")
        self.assertIn('"image_missing": "stills/nope.jpg"', html)
        self.assertIn("Image not found: ", html)  # rendered placeholder

    def test_existing_image_found_relative_to_input_not_cwd(self):
        from PIL import Image
        (self.tmp / "stills").mkdir()
        Image.new("RGB", (64, 80), (200, 100, 80)).save(
            self.tmp / "stills" / "hook.jpg")
        data = json.loads(EXAMPLE.read_text())
        data["shots"][0]["image"] = "stills/hook.jpg"
        src = self.tmp / "board.json"
        src.write_text(json.dumps(data))
        out = run("storyboard_interactive.py", str(src),
                  str(self.tmp / "b.html"), cwd="/")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("not found", out.stderr)
        self.assertIn("data:image/jpeg;base64,",
                      (self.tmp / "b.html").read_text(encoding="utf-8"))

    def test_shot_without_text_field_does_not_crash_sheet(self):
        data = json.loads(EXAMPLE.read_text())
        del data["shots"][0]["text"]
        src = self.tmp / "board.json"
        src.write_text(json.dumps(data))
        out = run("storyboard_sheet.py", str(src), str(self.tmp / "s.jpg"))
        self.assertEqual(out.returncode, 0, out.stderr)

    def test_input_text_cannot_break_out_of_script(self):
        data = json.loads(EXAMPLE.read_text())
        data["title"] = "</script><script>alert(1)</script>"
        data["shots"][0]["action"] = "<img src=x onerror=alert(1)>"
        src = self.tmp / "board.json"
        src.write_text(json.dumps(data))
        page = self.tmp / "b.html"
        out = run("storyboard_interactive.py", str(src), str(page))
        self.assertEqual(out.returncode, 0, out.stderr)
        html = page.read_text(encoding="utf-8")
        self.assertNotIn("</script><script>alert(1)", html)
        self.assertIn("\\u003c/script\\u003e", html)

    def test_invalid_hex_cli_error_is_readable(self):
        src = self.tmp / "bad.json"
        src.write_text(json.dumps({"palette_directions": [
            {"name": "Bad", "colors": [{"hex": "not-a-color"}]}]}))
        out = run("palette_board.py", str(src), str(self.tmp / "p.jpg"))
        self.assertEqual(out.returncode, 2)
        self.assertIn("invalid hex", out.stderr)
        self.assertNotIn("Traceback", out.stderr)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
class MotionTests(unittest.TestCase):
    def test_vertical_video_and_cut_excluded_from_motion(self):
        tmp = Path(tempfile.mkdtemp())
        video = tmp / "vertical.mp4"
        # 1s black, hard cut, 1s white: still scenes, one cut, no motion.
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi",
             "-i", "color=black:s=360x640:r=30:d=1", "-f", "lavfi",
             "-i", "color=white:s=360x640:r=30:d=1", "-filter_complex",
             "[0][1]concat=n=2:v=1:a=0", "-y", str(video)],
            check=True, capture_output=True)
        out = run("motion_measure.py", str(video), "--json")
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        w, h = result["sampled_frame_size"]
        self.assertLess(w, h)  # vertical stays vertical
        self.assertEqual(len(result["cuts_s"]), 1)
        self.assertAlmostEqual(result["cuts_s"][0], 1.0, delta=0.15)
        # The cut jump must not appear as a motion segment or velocity.
        self.assertEqual(result["motion_segments"], [])
        self.assertLess(max(result["velocity_profile"]), 0.05)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
