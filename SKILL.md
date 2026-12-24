---
name: storyboard-first
description: Before any edit, propose a content-based color palette and show a shot-by-shot storyboard for approval, so the user can change shots, order, text and palette before production begins. Use whenever raw footage or a text script arrives and an edit, reel or motion piece is about to be made.
---

# Storyboard First

## The gate

- Never go straight from raw footage or a text script to the final edit. First propose the palette and show the storyboard, then wait for the user's approval or changes. Production starts only after the storyboard is locked.

- Treat the storyboard as a contract. Shot order, framing, on-screen text, palette and timing decided here are what the edit must honour. Changes after lock are versioned, never silent.

## Read the material

- Identify what arrived: raw footage, stills, a text script, a reference reel, or a mix. Extract frames and measure palettes from footage with the Master Graphic Designer scripts before proposing anything.

- Talking footage gets transcribed before any shot breakdown. Read [transcription](references/transcription.md): the tested route is sherpa-onnx with the Whisper turbo model, language `fa` for Persian/Dari, producing timed segments that set shot boundaries, hook choice and on-screen text.

- A reference reel gets measured, not just looked at. Run `python3 scripts/motion_measure.py <reference.mp4>` to estimate cut points, where movement starts and stops, and the easing shape of each move, then match those timings in the storyboard instead of copying frames alone.

- Read the content for feeling before color. Name the emotion, audience, platform, format and exact size. A palette proposed without these is decoration.

## Propose the palette

- Read [palette proposal](references/palette-proposal.md) before suggesting colors.

- Offer two or three palette directions maximum, each with measured or named hex values, shares, accent logic, typography pairing and the feeling it creates. Recommend one and say why it fits this content.

- Ground the proposal in the material: colors already present in footage, the subject's world, the brand, and the named style if the user gave one.

- Show swatches, not adjectives. Generate a palette board with `python3 scripts/palette_board.py <palette.json> <output.jpg>`.

## Show the storyboard

- Read [storyboard method](references/storyboard-method.md) before breaking a script or footage into shots.

- Break the material into shots by beats: one idea per shot, hook first, closing line last, each shot with framing, camera, action, on-screen text, duration in frames and seconds, and sound cue.

- Generate a visual storyboard sheet with `python3 scripts/storyboard_sheet.py <storyboard.json> <output.jpg>` using reference stills when they exist and labelled panels when they do not.

- Prefer the interactive approval page: `python3 scripts/storyboard_interactive.py <storyboard.json> <output.html>`. It shows palette directions as selectable swatch cards and every shot with an approve checkbox and a change-notes box under that shot, saves decisions in the browser, and exports them as JSON. The user ticks, writes changes per shot, exports, and hands the JSON back; read it and revise exactly the shots that carry notes.

- Persian and Arabic text renders right-to-left with a Persian-capable font (Vazirmatn, Tahoma fallback) in the interactive page, and the sheet/palette scripts draw it right-aligned with the same font preference. Long action and text lines wrap in full; a truncated line on a panel is a bug, never a style.

- Present palette options and storyboard together, with the decisions the user owns clearly marked: palette choice, shot order, any shot to cut, add or reshoot, text changes, ending.

## Lock and hand over

- When the user approves, lock the storyboard as version one and carry its shot list, palette and timing into the edit, the manifest and the sound cue sheet unchanged.

- When the user changes something, revise the storyboard and show only the changed panels plus the new total duration. Never restart the whole board for a small change.

- Keep rejected palette directions and cut shots in the project notes. A rejected direction is information for the next piece.
