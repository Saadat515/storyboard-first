# Storyboard First

A Claude skill with a gate: never go straight from raw footage or a text script to the final edit.

First propose a content-based color palette and show a shot-by-shot storyboard. The user approves or changes shots, order, text and palette. Only a clean approval locks the board and starts production; change notes go back for a revised board and a second approval — the two paths never merge. The locked storyboard carries unchanged into the edit, the project manifest and the sound cue sheet.

## What is inside
- `SKILL.md` — the gate, reading the material, proposing the palette, showing the storyboard, locking and handing over. Scripts live next to it and resolve relative to the skill folder.
- `references/input-schema.md` — the one unified JSON input all board scripts read: board id/version, real format and fps, palette directions, shots with stable ids.
- `references/palette-proposal.md` — palette from content, emotion, audience and measured footage colors; faithful, styled and bold directions.
- `references/storyboard-method.md` — breaking material into shots, what each panel carries, timing, matching a reference's measured motion, the approval conversation.
- `references/transcription.md` — transcribe talking footage before storyboarding (sherpa-onnx + Whisper turbo, language `fa`, exact install/model/command), timed segments feeding the shot breakdown.
- `examples/storyboard.example.json` — a complete sample input; also the golden test input.
- `scripts/storyboard_common.py` — shared schema validation and normalisation (shares normalised to 100, readable errors, board/shot content hashes).
- `scripts/palette_board.py` — renders palette swatch boards for approval.
- `scripts/storyboard_sheet.py` — renders a visual storyboard sheet at the project's real aspect ratio from shot data and reference stills.
- `scripts/storyboard_interactive.py` — generates an interactive approval page: selectable palette cards (plus custom palette by hex or reference image), the full contract per shot at real framing, an approve checkbox and change-notes box under every shot, two separate handoffs (lock and start production vs send changes for review) as plain text to paste back, decisions saved per board id with stale decisions on changed shots discarded, Persian/Arabic RTL text with Vazirmatn loaded and Tahoma/system fallbacks, long lines wrapped in full. Export JSON is a secondary copy of the same decisions.
- `scripts/motion_measure.py` — measures a reference video's cut points, motion start/stop times and easing shape by frame differencing (cut jump excluded from motion, aspect ratio preserved), so timing is matched from evidence, not frames alone.
- `tests/test_storyboard.py` — golden tests over the example input and the approval contract. Run `python3 tests/test_storyboard.py`.

## Dependencies
- Python 3; Pillow for the palette board and sheet (`pip install Pillow`), used by the interactive page when present.
- `ffmpeg`/`ffprobe` on PATH for `motion_measure.py` and audio extraction.
- The sibling master-graphic-designer skill's scripts for measuring footage colors and extracting frames.
- sherpa-onnx + Whisper turbo for transcription (see `references/transcription.md`).

## Install
```bash
npx skills add Saadat515/storyboard-first -g -a claude-code
```

## License
MIT
