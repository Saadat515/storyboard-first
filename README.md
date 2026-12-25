# Storyboard First

**Approve the edit before you render it.**

Storyboard First is an agent skill that puts a human approval gate in front of
video production. From raw footage or a text script, the agent proposes a
content-based color palette and a shot-by-shot storyboard — each panel showing
a rendered preview frame of the planned edit, not just a raw still — and waits.
The user picks a palette, ticks shots, writes corrections directly on the
board, and submits. Production starts only after the board is locked.

The locked board is a contract: shot order, framing, camera, on-screen text,
sound cues, palette (hex, share, role) and timing are carried unchanged into
the edit. Any change after lock is a new board version and a new approval —
never a silent edit.

## Why

Rendering is the expensive step. Most rework comes from decisions that were
never shown to the user: palette, shot order, text, pacing. Storyboard First
moves those decisions to a cheap, visual, tickable board — and makes the
approval itself structured data the agent can act on exactly.

## How it works

1. **Read the material** — footage, stills, script, or a reference reel.
   Talking footage is transcribed first; reference motion is measured
   (cut points, easing shape), not eyeballed.
2. **Propose the palette** — two or three directions maximum, grounded in the
   footage and the content's feeling, shown as swatch cards with hex, share
   and role. One is recommended, with a reason.
3. **Show the storyboard** — every shot with framing, camera, action,
   on-screen text, sound cue, source and duration, at the project's real
   aspect ratio. The main panel is a **preview frame of the planned edit**
   (real typography, palette cards, layout) rendered from the same composition
   production will use; the raw still is a smaller, labelled secondary
   reference.
4. **Decide on the board** — pick a palette, approve each shot with a tick, or
   write a correction note under the shot it belongs to.
5. **Submit** — two separate paths, never merged:
   - **Lock storyboard — start production**: clean approval only (palette
     picked, every shot approved, no change notes).
   - **Send changes for review**: any change note sends the board back for
     revision and a second approval. A change note is never "approved with
     changes applied" — the user approves the revised board they can see.

Buttons are never disabled or silent. Clicking one before its conditions are
met opens a panel that says exactly what is missing and highlights it.
Decisions are matched by stable shot id and content hash, so a revised board
never silently resurrects stale ticks: unchanged shots keep their approval,
changed shots are reset and announced.

## Direct submit — no copy-paste

The user should never have to copy decisions out of the board and paste them
into chat, or download a JSON file. The decisions payload (board id, version,
board and shot hashes, palette, per-shot decisions) is fixed; only the
**transport** changes per platform. The skill auto-detects the environment and
uses the best available channel, in this order:

| Priority | Channel | Where | Status |
|---|---|---|---|
| 1 | **Native platform channel** | Muse Space — the board lives inside the host and submits straight to the agent | ✅ Tested end-to-end |
| 2 | **MCP App** (standard, `io.modelcontextprotocol/ui`) | Claude and ChatGPT hosts that support MCP Apps | 🚧 Planned — not in this package yet; state-read not yet tested |
| 3 | **Local MCP / localhost server** | Claude Code, Codex, Cursor and other local agents | 🚧 Coming soon — not in this package yet |
| 4 | **Hosted webhook** | Web models and mobile, only with the user's explicit consent | 🚧 Coming soon — not in this package yet |
| 5 | **Fallback** | Copy-to-clipboard summary or download decisions JSON — always available | ✅ In this package |

Only the Muse Space channel and the clipboard/JSON fallback work today.
Claude Artifact and ChatGPT app channels are planned adapters, not shipped:
until their state-read path is tested end-to-end, treat them as unverified.

See [INSTALL.md](INSTALL.md) for per-platform setup.

### Two-stage receipt

The board never claims "sent" on hope. Submission has two receipts:

1. **Stored** — the transport accepted and persisted the decisions.
2. **Read** — the agent fetched them and validated the board/shot hashes.

The UI shows both stages, so the user knows the model actually has their
decisions before they close the tab.

## Security

- **One-time, expiring token** per board for any network transport; the token
  is sent in a header or POST body — **never a secret in the URL**.
- **Hash validation**: submitted decisions must match the current board hash
  and per-shot hashes; stale or tampered submissions are rejected, and the
  lock path is re-validated server-side (palette picked, all shots approved,
  no notes) rather than trusting the client.
- **Idempotency key** on every submission, so a double-click or retry cannot
  create duplicate production runs.
- **Minimal payload**: decisions and hashes only — no base64 preview images,
  no footage, no credentials.
- **Hosted webhook is opt-in**: used only when the user explicitly chooses
  it. Short retention, and submissions are deleted after the "read" receipt.
- **Local by default**: the local transport binds `127.0.0.1` only and writes
  decisions into the project folder; data does not leave the device.

## Interface

The approval UI is minimal and quiet by design: palette swatches, preview
panels, one tick and one note field per shot, a non-sticky decision footer with a
live checklist, so the board always scrolls freely — palette selection
gates only the lock button, never scrolling (palette ✓/✗, approved n/N, notes n). **English is the default
language** in the published package; Persian/Arabic content renders
right-to-left with Vazirmatn. A Persian UI localization is planned
(coming soon); it is not activatable in the current package.

## Install

Per-platform instructions are in [INSTALL.md](INSTALL.md), including which
channels are available today and which are coming soon.

## Requirements

- Python 3. `Pillow` for the palette board and storyboard sheet
  (`pip install Pillow`); the interactive page uses it when present to shrink
  stills and embeds originals otherwise.
- `ffmpeg`/`ffprobe` on PATH for reference-motion measurement.
- Optional: a render engine (e.g. Remotion or Three.js) for L2 preview frames;
  without one, panels fall back to labelled mockups or source stills — never
  silently.

## License

MIT. See [LICENSE](LICENSE).
