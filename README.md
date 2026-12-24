# Storyboard First

A Claude skill with a gate: never go straight from raw footage or a text script to the final edit.

First propose a content-based color palette and show a shot-by-shot storyboard. The user approves or changes shots, order, text and palette. Only then does production begin, and the locked storyboard carries unchanged into the edit, the project manifest and the sound cue sheet.

## What is inside
- `SKILL.md` — the gate, reading the material, proposing the palette, showing the storyboard, locking and handing over.
- `references/palette-proposal.md` — palette from content, emotion, audience and measured footage colors; faithful, styled and bold directions.
- `references/storyboard-method.md` — breaking material into shots, what each panel carries, timing, matching a reference's measured motion, the approval conversation.
- `references/transcription.md` — transcribe talking footage before storyboarding (sherpa-onnx + Whisper turbo, language `fa`), timed segments feeding the shot breakdown.
- `scripts/palette_board.py` — renders palette swatch boards for approval.
- `scripts/storyboard_sheet.py` — renders a visual storyboard sheet from shot data and reference stills.
- `scripts/storyboard_interactive.py` — generates an interactive approval page: selectable palette cards, an approve checkbox and a change-notes box under every shot, final-approval handoff, Persian/Arabic RTL text with a Vazirmatn/Tahoma font stack, long lines wrapped in full.
- `scripts/motion_measure.py` — measures a reference video's cut points, motion start/stop times and easing shape by frame differencing, so timing is matched from evidence, not frames alone.

## Install
```bash
npx skills add Saadat515/storyboard-first -g -a claude-code
```

## License
MIT
