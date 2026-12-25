---
name: storyboard-first
description: Before any edit, propose a content-based color palette and show a shot-by-shot storyboard for approval, so the user can change shots, order, text and palette before production begins. Use whenever raw footage or a text script arrives and an edit, reel or motion piece is about to be made.
---

# Storyboard First

Scripts live next to this file and resolve relative to the skill folder (اسکریپت‌ها کنار همین فایل‌اند و نسبت به پوشه اسکیل حل می‌شوند): run them as `python3 scripts/<name>.py ...` from the skill folder, never by a machine-specific absolute path. Input and output paths you pass may point anywhere; image paths inside the input JSON resolve relative to that JSON file.

## Dependencies

- Python 3. `palette_board.py` and `storyboard_sheet.py` need Pillow (`pip install Pillow`); `storyboard_interactive.py` uses Pillow when present to shrink stills and embeds originals otherwise. `motion_measure.py` needs `ffmpeg`/`ffprobe` on PATH.
- Measuring footage colors and extracting frames uses the sibling **master-graphic-designer** skill's scripts (`scripts/palette.py`, `scripts/video_frames.py` in that skill's folder). If that skill is not installed, say so and measure another way — do not invent measured values.
- Transcription uses sherpa-onnx with the Whisper turbo model; exact install, model files and command are in [transcription](references/transcription.md).
- Every script takes `--help` and fails with one readable error line on bad input.

## The gate

- Never go straight from raw footage or a text script to the final edit. First propose the palette and show the storyboard, then wait for the user's approval or changes. Production starts only after the storyboard is locked.
- Treat the storyboard as a contract. Shot order, framing, camera, on-screen text, sound, source, palette (hex, share, role) and timing decided here are what the edit must honour. Changes after lock are a new board version, never silent.
- Approval has two separate paths and they never merge: a clean approval (palette picked, every shot approved, no change notes) locks the board and starts production; any change note sends the board back for revision and a second approval. A change note is never "approved with changes applied" — the user approves the revised board they can see.

## Read the material

- Identify what arrived: raw footage, stills, a text script, a reference reel, or a mix. Extract frames and measure palettes from footage with the Master Graphic Designer scripts before proposing anything.
- Talking footage gets transcribed before any shot breakdown. Read [transcription](references/transcription.md): the tested route is sherpa-onnx with the Whisper turbo model, language `fa` for Persian/Dari, producing timed segments that set shot boundaries, hook choice and on-screen text.
- A reference reel gets measured, not just looked at. Run `python3 scripts/motion_measure.py <reference.mp4>` to estimate cut points, where movement starts and stops, and the easing shape of each move, then match those timings in the storyboard instead of copying frames alone. The cut jump itself is excluded from its motion segments, and vertical video is sampled at its real aspect.
- Read the content for feeling before color. Name the emotion, audience, platform, format and exact size. A palette proposed without these is decoration.

## One input document

- Write one storyboard JSON in the unified schema — [input schema](references/input-schema.md), complete sample at `examples/storyboard.example.json` — and feed that same file to the palette board, the sheet and the interactive page. They read the same keys (`palette_directions`, `shots`); do not hand each script a differently shaped file.
- Give the board a stable `board_id`, a `version` you bump on every revision, the real `format` (width, height, fps), and stable shot `id`s you keep across revisions. Decisions are matched by shot id and content hash: a changed shot's old approval is discarded, unchanged shots keep theirs.
- Every shot carries framing, camera, action, on-screen text (or none), sound cue, source, image and duration in frames or seconds. The approval page shows all of it, plus total duration and fps, at the project's real aspect ratio — the user approves the actual framing, not a generic panel.
- Panels preview the planned edit, not the raw material: each shot's main panel is `preview_image`, a rendered frame of the planned look (real typography, palette cards, cutout, layout) from the same composition production will use, at the settled moment. The raw still (`source_image`, legacy `image`) is a smaller secondary reference. Fidelity: L2 engine still by default when a render engine exists, L1 mockup otherwise, L0 raw still only when the user explicitly wants speed — and then the panel is labelled "Source still — look not previewed", never silent.
- A missing still is a defect to fix, not a blank panel: the scripts warn by name and the panel says "Image not found". Fix the path (relative to the JSON file) or state plainly that the shot has no still yet.

## Propose the palette

- Read [palette proposal](references/palette-proposal.md) before suggesting colors.
- Offer two or three palette directions maximum, each with measured or named hex values, shares (normalised to 100), the role of each color, accent logic, typography pairing and the feeling it creates. Recommend one and say why it fits this content.
- Ground the proposal in the material: colors already present in footage, the subject's world, the brand, and the named style if the user gave one.
- Show swatches, not adjectives. Generate a palette board with `python3 scripts/palette_board.py <storyboard.json> <output.jpg>`.

## Show the storyboard

- Read [storyboard method](references/storyboard-method.md) before breaking a script or footage into shots.
- Break the material into shots by beats: one idea per shot, hook first, closing line last, each shot with framing, camera, action, on-screen text, duration in frames and seconds, sound cue and source.
- Generate a visual storyboard sheet with `python3 scripts/storyboard_sheet.py <storyboard.json> <output.jpg>` using reference stills when they exist and labelled panels when they do not.
- Prefer the interactive approval page: `python3 scripts/storyboard_interactive.py <storyboard.json> <output.html>`. It shows palette directions as selectable swatch cards (plus a custom palette by hex codes or reference image) and every shot's full contract with an approve checkbox and a change-notes box under that shot. Decisions save in the browser under the board id, stamped with the board and per-shot hashes, so a revised board never silently resurrects stale ticks or notes.
- The main handoff is plain text: the page's **Lock storyboard — start production** button (clean approval only: palette picked, every shot approved, no notes) and **Send changes for review** button (works whenever a change note exists, even with undecided shots, which it reports as undecided) each open a confirmation panel with a human summary + decisions JSON, copy it to the clipboard, and tell the user to paste it back into the chat — a local HTML board cannot message the model by itself. Buttons are never disabled or silent: clicking one before its conditions are met opens a panel listing exactly what is missing and highlights it. Read the pasted text and act on exactly what it says. Export JSON is only a secondary, machine-readable copy of the same decisions — never ask the user for JSON as the main path.
- Persian and Arabic text renders right-to-left in the interactive page, which loads Vazirmatn with Tahoma/system fallbacks; the sheet and palette scripts draw it right-aligned with a Persian-capable font found on the system (Vazirmatn, Noto Arabic, Tahoma, Arial). Long action and text lines wrap in full; a truncated line on a panel is a bug, never a style.
- Present palette options and storyboard together, with the decisions the user owns clearly marked: palette choice, shot order, any shot to cut, add or reshoot, text changes, ending.

## Lock and hand over

- When the user locks, the pasted handoff is the complete contract: board id, version and hash, format, fps, total frames/seconds, chosen palette with hex/share/role, rejected directions, and every shot's framing, camera, action, on-screen text, sound, source and timing. Carry it unchanged into the edit, the manifest and the sound cue sheet. If anything in production must deviate, that is a new board version and a new approval, not a quiet edit.
- When the user sends changes, revise exactly the shots that carry notes, keep approved shots and their ids unchanged, bump `version`, and show the full revised board for the second approval. Never restart the whole board for a small change, and never start production from a change request.
- Keep rejected palette directions and cut shots in the project notes. A rejected direction is information for the next piece.
