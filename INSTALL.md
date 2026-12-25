# Installing Storyboard First

Storyboard First has two parts: the **skill** (board generation, palette
proposal, decision contract) and a **transport** (how submitted decisions get
back to the agent without copy-paste). Pick your platform below; the skill is designed to
auto-detects the best transport available and falls back gracefully.

The decisions payload is identical on every platform: board id, version,
board and per-shot hashes, chosen palette, and per-shot approve/note
decisions. Only the channel changes.

---

## Claude Code (local agent) — 🚧 local transport coming soon

> The skill installs and generates boards today; the bundled local server
> (`serve_board.py`) is **not in this package yet**. Until it ships, use the
> fallback below (copy summary / download JSON). The steps after install
> describe the planned transport, not runnable commands.

1. Install the skill into your skills directory:

   ```bash
   git clone https://github.com/Saadat515/storyboard-first \
     ~/.claude/skills/storyboard-first
   pip install Pillow   # palette board + storyboard sheet
   ```

2. *(Coming soon)* A bundled local transport will bind `127.0.0.1` only,
   print a one-time board link, and write submitted decisions to
   `./my-reel/decisions.json` for the agent to read directly, with
   **Stored** then **Read** receipts. No runnable command is provided here
   because the file does not exist in this package yet.

Notes: the token is one-time and expiring, sent in a header — never in the
URL. A phone cannot reach your laptop's `localhost`; for mobile approval use
the hosted webhook option below, with your explicit consent.

## Codex / Cursor (MCP local) — 🚧 coming soon

> The bundled MCP server (`mcp_server.py`) is **not in this package yet**;
> do not add it to your MCP config until it ships. Planned design below.

1. Clone the skill as above.
2. *(Coming soon)* Register the bundled MCP server in your agent's MCP
   config once it ships; no config snippet is given here because the
   server file does not exist in this package yet.

3. *(Planned)* The server will expose `publish_board`, `submit_decisions`, `get_decisions`
   and `lock_board`. The agent publishes the board, you approve in the served
   page, and the agent fetches decisions with `get_decisions` — data never
   leaves the device.

## Claude (Artifact) — 🚧 planned, unverified

> Planned adapter, not shipped or state-read tested yet. Do not rely on
> direct submit inside a Claude Artifact until this is verified; use the
> fallback below.

1. Add the skill to Claude (Settings → Capabilities → Skills, or your
   workspace's skill library) from the GitHub repository.
2. *(Planned)* Ask Claude to storyboard your script/footage; it would publish
   the board as an Artifact with persistent storage for in-place approval.

Honest limit: an Artifact cannot guarantee waking the model by itself — the
read happens on your next message or the agent's next check. The two-stage
receipt shows you exactly when that happens.

## ChatGPT (MCP App) — 🚧 planned, unverified

> Planned adapter, not shipped or state-read tested yet. There is no
> hosted server URL to add today; use the fallback below.

1. *(Planned)* Add the Storyboard First MCP server as a connector/app in
   ChatGPT once a hosted or self-hosted server ships; the board would
   render in-chat and submit `submit_decisions` to the model.

The same MCP App implementation is intended to serve Claude hosts that
support the standard — one build, both platforms — once built and tested.

## Muse (Space) — ✅ tested

Best for: Muse users; the most direct channel, and the only direct-submit
channel verified end-to-end today.

1. Install the skill in Muse's custom skills.
2. The agent publishes each board into the **Storyboard Approvals** Space
   (preview images included). One Space hosts all boards, keyed by board id
   and hash.
3. Approve in the Space and submit — the contract is delivered to the agent
   and wakes it directly. No copy-paste, no file download.

## Generic webhook (any other model / hosted) — 🚧 coming soon

> The reference receiver examples (`examples/webhook/`) are **not in this
> package yet**. Planned design below; **opt-in only** when it ships.

1. *(Coming soon)* Deploy a reference receiver or use a hosted endpoint you
   trust, configure the board with the endpoint and a per-board one-time
   expiring token (header, never URL), and submit POSTs the decisions
   payload for the agent to validate. No deploy commands are given here
   because the examples do not exist in this package yet.

## Fallback (always available)

If no transport is reachable, the board still works: **Lock** and **Send
changes** open a confirmation panel with a human-readable summary plus the
decisions JSON, copy it to the clipboard, and offer a JSON download. Paste it
into the chat and the agent acts on exactly what it says. This is the safety
net, not the intended experience.

## Security checklist (all transports)

- One-time, expiring token per board; no secret in any URL.
- Board and per-shot hash validation on receipt; lock re-validated
  server-side.
- Idempotency key per submission — retries never double-start production.
- Payload is decisions and hashes only; no base64 images, no footage.
- Hosted transport only with explicit user consent; short retention; delete
  after read.
- Local transport binds `127.0.0.1` only.

## Interface language

English is the default UI language in the published package. Persian/Arabic
shot content renders right-to-left (Vazirmatn with system fallbacks). A Persian UI localization is planned
(coming soon) and is not activatable in the current package.
