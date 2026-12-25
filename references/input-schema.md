# Unified input schema

One JSON document feeds all three board scripts — `palette_board.py`,
`storyboard_sheet.py`, `storyboard_interactive.py` — with the same keys.
Complete sample: `examples/storyboard.example.json` (also the golden test
input; run `python3 tests/test_storyboard.py`).

```json
{
  "board_id": "bloom-reel",
  "version": 1,
  "title": "Why flowers are a beautiful gift",
  "format": {"width": 1080, "height": 1350, "fps": 30},
  "palette_directions": [
    {"id": "faithful-pastel", "name": "Faithful pastel",
     "feeling": "Soft morning light, calm and tender",
     "colors": [{"hex": "#F6E8E4", "share": 45, "role": "base background"}]}
  ],
  "shots": [
    {"id": "hook", "name": "Hook",
     "framing": "extreme close-up", "camera": "slow push-in",
     "action": "Petal opens; a hand lifts the rose",
     "text": "A flower says it first",
     "sound": "soft piano note", "source": "generated still + AI loop",
     "image": "stills/hook.jpg", "duration_frames": 60}
  ]
}
```

## Board fields

- `board_id` (string, stable): identity of this board across revisions.
  Saved browser decisions are keyed by it. Defaults to a slug of the title.
- `version` (number): bump on every revision. Together with a content hash
  of the whole board it stamps the approval page and the handoff.
- `title` (string).
- `format.width`, `format.height`, `format.fps`: the real output size and
  frame rate. Panels render at this exact aspect ratio. `format.aspect`
  (`"9:16"`) may stand in for width/height. Missing format warns and
  assumes 1080×1920 at 30 fps — set it, framing approval depends on it.

## Palette directions

- `id` (unique; defaults to a slug of `name`), `name`, `feeling`.
- `colors[]`: `hex` (`#RGB` or `#RRGGBB`; anything else is a readable
  error naming the direction and color), `share` (percent; shares are
  normalised to total 100, missing shares split evenly), `role` (the job
  of the color: base, accent, typography…).

## Shots

- `id` (unique, stable across revisions; defaults to a slug of `name`).
  Decisions are matched by id, never by position — keep ids when revising,
  or the shot is treated as new.
- `name`, `framing`, `camera`, `action`, `text` (on-screen text exactly as
  it will appear; omit or leave empty for none — a missing `text` field
  never breaks rendering), `sound` (voice line, music event, effect),
  `source` (raw footage, generated still, AI loop, hand-built motion).
- `preview_image`: rendered frame of the **planned edit** (typography,
  palette cards, cutout, layout at delivery aspect, settled moment after
  entrances) from the same composition production will use. This is the
  main panel image. Default fidelity L2 (engine still) whenever a render
  engine exists; L1 static mockup otherwise.
- `source_image`: raw source still, secondary reference only (small inset
  on the page). Legacy `image` is accepted as `source_image`.
- Panel contract: page and sheet prefer `preview_image` and label it
  "Edit preview — planned look"; with only a source still the panel is
  labelled "Source still — look not previewed" so the gap is visible,
  never silent. `panel_kind` (preview/source/none) is derived, exported
  in decisions, and covered by the shot hash — changing the preview
  drops stale approvals. Paths resolve **relative to the input JSON
  file**; a missing file warns and the panel says "Image not found: …".
- Duration: `duration_frames` or `duration_seconds` (frames win if both
  disagree). Start/end in frames and seconds, total duration and fps are
  derived and shown on the page, the sheet and the locked handoff.

## Legacy aliases (still accepted, normalised away)

`directions` for `palette_directions`; `frames`, `duration_s`, `seconds`
for duration; `image` for `source_image`; `time: "0-5s"` for a duration range; top-level
`width`/`height`/`fps`/`aspect` for `format`.

## Decisions, versioning, handoff

- The approval page stores decisions in `localStorage` under
  `storyboard-decisions:<board_id>`, stamped with the board hash and a
  per-shot content hash. On a revised board, unchanged shots keep their
  decisions (matched by id); a changed shot's old tick/note is discarded
  and the page says which shots were reset.
- Two paths, never merged: **lock** (palette picked, every shot approved,
  zero change notes) produces the complete locked contract as plain text
  and starts production; **send changes** (change notes exist, every shot
  decided) produces a revision request that explicitly does not start
  production and asks for a re-shown board and second approval.
- The plain-text handoff is the main path; Export JSON is a secondary,
  machine-readable copy of the same decisions.
