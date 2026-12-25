#!/usr/bin/env python3
"""Generate an interactive storyboard approval page.

Usage: storyboard_interactive.py <storyboard.json> <output.html>

Input is the unified schema (references/input-schema.md,
examples/storyboard.example.json): board_id, version, title, format
{width, height, fps}, palette_directions, shots. Image paths resolve
relative to the input JSON file; a missing image warns on stderr and shows
an explicit placeholder on the page, never a silent blank panel.

The page shows the full contract per shot (framing, camera, action,
on-screen text, sound, source, duration in frames and seconds) at the
project's real aspect ratio, plus format, fps and total duration.

Two separate approval paths:
- "Lock storyboard — start production" only when a palette is picked,
  every shot is approved and no change notes exist. The plain-text
  handoff it produces is the complete locked contract.
- "Send changes for review" whenever change notes exist (undecided
  shots do not block it; they are reported as undecided). Its handoff
  tells the model to revise and re-show the board, NOT to start
  production.
Export JSON is a secondary, machine-readable copy of the same decisions.

Buttons are never disabled and never silent: a click that cannot proceed
opens a visible panel listing exactly what is missing and highlights it;
a click that succeeds opens a confirmation panel with the human summary
+ decisions JSON, copies it to the clipboard (fallback: select the text
for manual copy) and offers a JSON download. A local HTML board cannot
message the model by itself, so the panel tells the user, in Persian and
English, to paste the copied text back into the chat.

Decisions persist in localStorage under the board_id, stamped with the
board version hash and a per-shot hash. On a revised board, decisions are
matched by shot id and any shot whose content changed has its old
decision discarded (with an on-page notice), instead of stale ticks and
notes silently returning by position.
"""
import argparse
import base64
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from storyboard_common import SchemaError, cli_guard, load_board, \
    resolve_image


def image_src(kind, value, shot, warnings):
    if kind == "none" or kind == "missing":
        return ""
    if kind == "url":
        return value
    p = Path(value)
    try:
        from PIL import Image
        img = Image.open(p).convert("RGB")
        img.thumbnail((720, 1280))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=82)
        return "data:image/jpeg;base64," + \
            base64.b64encode(buf.getvalue()).decode()
    except ImportError:
        mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png", ".webp": "image/webp"}.get(
                    p.suffix.lower(), "image/jpeg")
        return f"data:{mime};base64," + \
            base64.b64encode(p.read_bytes()).decode()
    except Exception as e:
        warnings.append(f"shot {shot['id']!r}: could not read image "
                        f"{shot['image']} ({e}); placeholder shown.")
        shot["image_missing"] = shot["image"]
        return ""


def build_page(board, input_dir, warnings):
    for shot in board["shots"]:
        kind, value, warning = resolve_image(shot, input_dir)
        if warning:
            warnings.append(warning)
        shot["image_missing"] = value if kind == "missing" else ""
        shot["src"] = image_src(kind, value, shot, warnings)
        shot["source_src"] = ""
        if shot.get("preview_image") and shot.get("source_image") \
                and shot["source_image"] != shot["preview_image"]:
            sk, sv, sw = resolve_image(
                {**shot, "image": shot["source_image"]}, input_dir)
            if sw:
                warnings.append(sw)
            shot["source_src"] = image_src(sk, sv, shot, warnings)
    payload = json.dumps(board, ensure_ascii=False)
    # Escape for safe embedding inside <script>: input text must never be
    # able to close the script tag or start an HTML comment.
    payload = payload.replace("&", "\\u0026").replace("<", "\\u003c") \
        .replace(">", "\\u003e").replace("\u2028", "\\u2028") \
        .replace("\u2029", "\\u2029")
    fmt = board["format"]
    return TEMPLATE.replace("__DATA__", payload) \
        .replace("__ASPECT__", f"{fmt['width']} / {fmt['height']}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate an interactive storyboard approval page "
                    "from a storyboard JSON (see references/input-schema.md).")
    parser.add_argument("input", help="storyboard JSON file")
    parser.add_argument("output", help="output HTML file")
    args = parser.parse_args()
    board, warnings, input_dir = load_board(args.input)
    if not board["shots"]:
        raise SchemaError("input has no shots; add at least one shot")
    html = build_page(board, input_dir, warnings)
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    Path(args.output).write_text(html, encoding="utf-8")
    print(f"wrote {args.output} with {len(board['shots'])} interactive "
          f"panels (board {board['board_id']} v{board['version']}, "
          f"hash {board['board_hash']})")
    return 0


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Storyboard approval</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;700&display=swap" rel="stylesheet">
<style>
:root{--panel-aspect:__ASPECT__}
html,body{height:auto;overflow-y:auto;-webkit-overflow-scrolling:touch}
body{font-family:Vazirmatn,Tahoma,"Segoe UI",system-ui,sans-serif;margin:0;background:#111;color:#eee;touch-action:pan-y}
img{-webkit-user-drag:none;user-select:none;touch-action:pan-y}
.rtl{direction:rtl;text-align:right;font-family:Vazirmatn,Tahoma,"Segoe UI",system-ui,sans-serif}
.wrap{white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;line-height:1.6}
header{padding:20px 24px}h1{margin:0 0 6px;font-size:22px}
.sub{color:#aaa;font-size:14px;line-height:1.7}
#notice{display:none;margin:0 24px 12px;padding:10px 14px;border:1px solid #a86a1c;border-radius:10px;color:#ffcf8a;font-size:14px}
.palette{display:flex;gap:16px;flex-wrap:wrap;padding:0 24px 8px}
.direction{border:2px solid #333;border-radius:14px;padding:14px;cursor:pointer;min-width:260px;flex:1}
.direction.selected{border-color:#ff6b35}
.swatches{display:flex;height:44px;border-radius:8px;overflow:hidden;margin:10px 0}
.swatches div{height:100%}
.hexes{font-size:12px;color:#bbb;line-height:1.7}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px;padding:24px}
.card{background:#1b1b1b;border:2px solid #2c2c2c;border-radius:16px;overflow:hidden}
.card.approved{border-color:#3fae5a}
.card img{width:100%;aspect-ratio:var(--panel-aspect);object-fit:cover;display:block;background:#222}
.placeholder{aspect-ratio:var(--panel-aspect);display:flex;flex-direction:column;gap:8px;align-items:center;justify-content:center;color:#888;padding:16px;text-align:center}
.placeholder .missing{color:#ffcf8a;font-size:14px}
.panel-kind{background:#111;color:#f6efda;font-size:13px;padding:6px 10px}
.source-ref{display:flex;gap:8px;align-items:center;padding:6px 10px;background:#1a1a1a;color:#aaa;font-size:12px}
.source-ref img{width:54px;aspect-ratio:var(--panel-aspect);object-fit:cover}
.body{padding:14px}
.meta{font-size:13px;color:#aaa}
.contract{margin:10px 0;font-size:13px;line-height:1.65}
.contract dt{color:#888;float:left;clear:left;width:86px}
.contract dd{margin:0 0 3px 94px;overflow-wrap:anywhere;word-break:break-word}
.text{font-size:13px;color:#ffb59d;white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-word;line-height:1.6}
.card strong,.meta,.direction strong,.hexes{overflow-wrap:anywhere;word-break:break-word;line-height:1.6}
label.approve{display:flex;gap:8px;align-items:center;margin:12px 0 8px;font-size:15px;cursor:pointer}
input[type=checkbox]{width:20px;height:20px;accent-color:#3fae5a}
textarea{width:100%;box-sizing:border-box;min-height:64px;border-radius:10px;border:1px solid #444;background:#111;color:#eee;padding:10px;font:inherit;font-size:14px}
footer{background:#111;border-top:1px solid #333;padding:14px 24px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
button{background:#ff6b35;color:#fff;border:0;border-radius:999px;padding:12px 22px;font-size:15px;cursor:pointer}
button.secondary{background:#333}
button.ready{background:#3fae5a}
button.not-ready{background:#3a3a3a;color:#bbb}
#status{color:#ddd;font-size:15px;line-height:1.7}
.needs-attention{outline:3px solid #ffb020;outline-offset:3px}
#handoff{display:none;position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.78);
align-items:center;justify-content:center;padding:16px;box-sizing:border-box}
#handoff-card{background:#1b1b1b;border:2px solid #3fae5a;border-radius:18px;max-width:760px;
width:100%;max-height:92vh;overflow-y:auto;padding:22px;box-sizing:border-box}
#handoff-card.warn{border-color:#ffb020}
#handoff-title{font-size:21px;margin:0 0 8px;line-height:1.6}
#handoff-intro{line-height:1.8;margin:0 0 10px}
#handoff-copy-status{font-weight:700;line-height:1.8;margin:0 0 12px}
#handoff-text{min-height:200px;direction:ltr;text-align:left}
.handoff-actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}
</style></head><body>
<header><h1 id="title"></h1><div class="sub" id="board-meta"></div>
<div class="sub">Pick a palette and decide every shot. Approve all shots with no change notes to lock and start production; if you write changes, send them back for a revised board and a second approval.</div></header>
<div id="notice"></div>
<div class="palette" id="palette"></div>
<div style="padding:0 24px 8px">
<div class="direction" id="custom-direction">
<strong>Your own palette</strong>
<div class="meta">Add hex codes, or upload a reference image and its colors are extracted.</div>
<div class="swatches" id="custom-swatches"></div>
<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
<input id="hex-input" placeholder="#B3543F" style="background:#111;color:#eee;border:1px solid #444;border-radius:8px;padding:9px;width:110px">
<input type="color" id="color-input" value="#b3543f" style="width:44px;height:38px;border:0;background:none">
<button class="secondary" id="add-hex" style="padding:9px 16px">Add color</button>
<label style="background:#333;border-radius:999px;padding:9px 16px;cursor:pointer;font-size:14px">Upload image<input type="file" id="image-input" accept="image/*" style="display:none"></label>
<button class="secondary" id="clear-custom" style="padding:9px 16px">Clear</button>
</div>
<div class="hexes" id="custom-hexes"></div>
</div>
</div>
<div class="grid" id="grid"></div>
<footer>
<button id="approve-all" class="secondary" type="button">Approve all shots · تأیید همه شات‌ها</button>
<button id="lock" type="button">Lock storyboard — start production · قفل و شروع تولید</button>
<button id="send-changes" type="button">Send changes for review · ارسال اصلاحات</button>
<button class="secondary" id="export" type="button">Export decisions (JSON)</button>
<span id="status"></span>
</footer>
<div id="handoff" role="dialog" aria-modal="true">
<div id="handoff-card">
<h2 id="handoff-title"></h2>
<p id="handoff-intro"></p>
<p id="handoff-copy-status"></p>
<textarea id="handoff-text" dir="auto" readonly></textarea>
<div class="handoff-actions">
<button id="handoff-copy" type="button">Copy again · کپی دوباره</button>
<button id="handoff-download" class="secondary" type="button">Download JSON</button>
<button id="handoff-goto" class="secondary" type="button" style="display:none">Show me what is missing · نشونم بده چی کمه</button>
<button id="handoff-close" class="secondary" type="button">Close · بستن</button>
</div>
</div>
</div>
<script>
const data = __DATA__;
const STORAGE_KEY = 'storyboard-decisions:' + data.board_id;
let selectedPalette = null; // {kind,id,name,hash,colors:[{hex,share,role}]}
let customColors = [];
const RTL_RE = /[\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFF]/;
function isRTL(s) { return RTL_RE.test(String(s || '')); }
function dirAttrs(s) { return isRTL(s) ? ' dir="rtl" lang="fa" class="rtl wrap"' : ' dir="ltr" class="wrap"'; }
function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function fmtDur(shot) {
  if (shot.duration_frames == null) return 'duration not set';
  return shot.duration_frames + ' frames · ' + shot.duration_seconds + 's' +
    ' (' + shot.start_seconds + 's–' + shot.end_seconds + 's, frames ' +
    shot.start_frames + '–' + shot.end_frames + ')';
}
const titleEl = document.getElementById('title');
titleEl.textContent = data.title || 'Storyboard';
if (isRTL(data.title)) { titleEl.dir = 'rtl'; titleEl.lang = 'fa'; titleEl.classList.add('rtl'); }
titleEl.classList.add('wrap');
document.getElementById('board-meta').textContent =
  'Board ' + data.board_id + ' · version ' + data.version + ' · hash ' + data.board_hash +
  ' · format ' + data.format.width + '×' + data.format.height + ' · ' + data.format.fps + ' fps' +
  ' · total ' + data.total_frames + ' frames · ' + data.total_seconds + 's' +
  ' · ' + data.shots.length + ' shots';
const paletteEl = document.getElementById('palette');
(data.palette_directions || []).forEach(d => {
  const el = document.createElement('div');
  el.className = 'direction';
  el.dataset.paletteId = d.id;
  el.innerHTML = `<strong${dirAttrs(d.name)}>${esc(d.name)}</strong><div class="meta"${isRTL(d.feeling) ? ' dir="rtl" lang="fa"' : ''} style="${isRTL(d.feeling) ? 'text-align:right' : ''}">${esc(d.feeling || '')}</div>` +
    `<div class="swatches">${d.colors.map(c => `<div style="background:${esc(c.hex)};width:${Number(c.share) || 0}%"></div>`).join('')}</div>` +
    `<div class="hexes">${d.colors.map(c => `<span dir="ltr">${esc(c.hex)}</span> ${Number(c.share)}% <span${dirAttrs(c.role)}>${esc(c.role || '')}</span>`).join('<br>')}</div>`;
  el.onclick = () => {
    selectedPalette = {kind: 'direction', id: d.id, name: d.name, hash: d.hash, colors: d.colors};
    markSelectedPalette();
    save();
  };
  paletteEl.appendChild(el);
});
function markSelectedPalette() {
  document.querySelectorAll('.direction').forEach(x => x.classList.remove('selected'));
  if (!selectedPalette) return;
  if (selectedPalette.kind === 'custom') {
    document.getElementById('custom-direction').classList.add('selected');
  } else {
    const el = document.querySelector(`.direction[data-palette-id="${CSS.escape(selectedPalette.id)}"]`);
    if (el) el.classList.add('selected');
  }
}
function renderCustom() {
  const share = customColors.length ? 100 / customColors.length : 0;
  document.getElementById('custom-swatches').innerHTML =
    customColors.map(h => `<div style="background:${esc(h)};width:${share}%"></div>`).join('');
  document.getElementById('custom-hexes').innerHTML =
    customColors.map(h => esc(h) + ' ' + share.toFixed(1) + '%').join('<br>');
  if (customColors.length) {
    selectedPalette = {kind: 'custom', id: 'custom', name: 'Custom', hash: null,
      colors: customColors.map(h => ({hex: h, share: Math.round(share * 10) / 10, role: ''}))};
  } else if (selectedPalette && selectedPalette.kind === 'custom') {
    selectedPalette = null;
  }
  markSelectedPalette();
  save();
}
function addCustom(hex) {
  hex = String(hex || '').trim().toUpperCase();
  if (!hex.startsWith('#')) hex = '#' + hex;
  if (!/^#[0-9A-F]{6}$/.test(hex)) {
    document.getElementById('status').textContent = 'Enter a hex code like #B3543F.';
    return;
  }
  if (!customColors.includes(hex)) customColors.push(hex);
  renderCustom();
}
document.getElementById('add-hex').onclick = () => {
  const input = document.getElementById('hex-input');
  addCustom(input.value || document.getElementById('color-input').value);
  input.value = '';
};
document.getElementById('hex-input').addEventListener('keydown', e => {
  if (e.key === 'Enter') document.getElementById('add-hex').click();
});
document.getElementById('clear-custom').onclick = () => { customColors = []; renderCustom(); };
document.getElementById('image-input').onchange = e => {
  const file = e.target.files[0];
  if (!file) return;
  const img = new Image();
  img.onload = () => {
    const canvas = document.createElement('canvas');
    const size = 80;
    canvas.width = size; canvas.height = size;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(img, 0, 0, size, size);
    const pixels = ctx.getImageData(0, 0, size, size).data;
    const buckets = {};
    for (let i = 0; i < pixels.length; i += 16) {
      const r = pixels[i], g = pixels[i + 1], b = pixels[i + 2];
      const key = [r >> 5, g >> 5, b >> 5].join(',');
      buckets[key] = buckets[key] || {n: 0, r: 0, g: 0, b: 0};
      buckets[key].n++; buckets[key].r += r; buckets[key].g += g; buckets[key].b += b;
    }
    customColors = Object.values(buckets).sort((a, b) => b.n - a.n).slice(0, 6)
      .map(v => '#' + [v.r, v.g, v.b].map(x =>
        Math.round(x / v.n).toString(16).padStart(2, '0')).join('').toUpperCase());
    renderCustom();
    document.getElementById('status').textContent =
      'Palette extracted from your image: ' + customColors.join(', ');
  };
  img.src = URL.createObjectURL(file);
};
const grid = document.getElementById('grid');
data.shots.forEach((shot, i) => {
  const card = document.createElement('div');
  card.className = 'card';
  card.dataset.shotId = shot.id;
  const rows = [
    ['Framing', shot.framing], ['Camera', shot.camera], ['Action', shot.action],
    ['Sound', shot.sound], ['Source', shot.source], ['Duration', fmtDur(shot)]
  ].filter(([, v]) => v);
  card.innerHTML =
    (shot.src ? `<img src="${esc(shot.src)}" alt="${esc(shot.name)}">` +
      `<div class="panel-kind">${shot.panel_kind === 'preview' ? 'Edit preview — planned look' : 'Source still — look not previewed'}</div>` +
      (shot.source_src ? `<div class="source-ref"><img src="${esc(shot.source_src)}" alt="source still"><span>source still</span></div>` : '')
      : `<div class="placeholder"><div${dirAttrs(shot.name)}>${esc(shot.name)}</div>` +
        (shot.image_missing ? `<div class="missing">Image not found: ${esc(shot.image_missing)}</div>` : '') +
        `</div>`) +
    `<div class="body"><strong${dirAttrs(shot.name)}>${i + 1}. ${esc(shot.name)}</strong> <span class="meta" dir="ltr">${esc(shot.id)}</span>` +
    `<dl class="contract">${rows.map(([k, v]) =>
      `<dt>${k}</dt><dd${isRTL(v) ? ' dir="rtl" lang="fa"' : ' dir="ltr"'} style="${isRTL(v) ? 'text-align:right' : ''}">${esc(v)}</dd>`).join('')}</dl>` +
    `<div class="text"${isRTL(shot.text) ? ' dir="rtl" lang="fa"' : ' dir="ltr"'} style="${isRTL(shot.text) ? 'text-align:right' : ''}">${shot.text ? 'TEXT: ' + esc(shot.text) : 'no on-screen text'}</div>` +
    `<label class="approve"><input type="checkbox" data-shot-id="${esc(shot.id)}"> Approve this shot</label>` +
    `<textarea data-shot-id="${esc(shot.id)}" dir="auto" placeholder="Change for this shot: framing, text, order, cut it..."></textarea></div>`;
  grid.appendChild(card);
});
function shotInput(id) { return document.querySelector(`input[data-shot-id="${CSS.escape(id)}"]`); }
function shotNote(id) { return document.querySelector(`textarea[data-shot-id="${CSS.escape(id)}"]`); }
function decisions() {
  return {
    board_id: data.board_id,
    board_version: data.version,
    board_hash: data.board_hash,
    title: data.title,
    format: data.format,
    total_frames: data.total_frames,
    total_seconds: data.total_seconds,
    palette: selectedPalette,
    rejected_palette_directions: (data.palette_directions || [])
      .filter(d => !selectedPalette || d.id !== selectedPalette.id),
    shots: data.shots.map(shot => ({
      id: shot.id, name: shot.name, shot_hash: shot.hash,
      framing: shot.framing, camera: shot.camera, action: shot.action,
      text: shot.text, sound: shot.sound, source: shot.source,
      image: shot.image, preview_image: shot.preview_image,
      source_image: shot.source_image, panel_kind: shot.panel_kind,
      duration_frames: shot.duration_frames,
      duration_seconds: shot.duration_seconds,
      start_frames: shot.start_frames, end_frames: shot.end_frames,
      start_seconds: shot.start_seconds, end_seconds: shot.end_seconds,
      approved: shotInput(shot.id).checked,
      change: shotNote(shot.id).value.trim()
    }))
  };
}
function refreshButtons(d) {
  // Buttons are NEVER disabled: a disabled button swallows clicks with no
  // feedback, which reads as "the button is broken". Readiness is shown
  // by colour; clicking a not-ready button explains what is missing.
  const undecided = d.shots.filter(s => !s.approved && !s.change);
  const changes = d.shots.filter(s => s.change);
  const approved = d.shots.filter(s => s.approved);
  const lockReady = !!(d.palette && !undecided.length && !changes.length &&
    d.shots.every(s => s.approved));
  const sendReady = changes.length > 0;
  const lockBtn = document.getElementById('lock');
  const sendBtn = document.getElementById('send-changes');
  lockBtn.disabled = false;
  sendBtn.disabled = false;
  lockBtn.classList.toggle('ready', lockReady);
  lockBtn.classList.toggle('not-ready', !lockReady);
  lockBtn.setAttribute('aria-disabled', String(!lockReady));
  sendBtn.classList.toggle('ready', sendReady);
  sendBtn.classList.toggle('not-ready', !sendReady);
  sendBtn.setAttribute('aria-disabled', String(!sendReady));
  let hint = '';
  if (changes.length) hint = ' · ' + changes.length +
    ' اصلاح نوشته شده — «ارسال اصلاحات» آماده است / change note(s) written — Send changes is ready';
  else if (lockReady) hint = ' · آماده قفل کردن است / ready to lock';
  else if (!d.palette) hint = ' · هنوز پالت رنگ انتخاب نشده / palette not picked yet';
  else if (undecided.length) hint = ' · شات‌های بدون تصمیم: ' +
    undecided.map(s => s.id).join(', ') + ' / undecided shots';
  document.getElementById('status').textContent =
    'پالت / Palette: ' + (d.palette ? '✓ ' + d.palette.name : '✗') +
    ' · تأییدشده / Approved: ' + approved.length + '/' + d.shots.length +
    ' · اصلاح / Notes: ' + changes.length + hint;
}
function save() {
  const d = decisions();
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({
      board_id: d.board_id, board_hash: d.board_hash, palette: d.palette,
      shots: Object.fromEntries(d.shots.map(s => [s.id,
        {approved: s.approved, change: s.change, shot_hash: s.shot_hash}]))
    }));
  } catch (e) {}
  refreshButtons(d);
}
document.addEventListener('input', save);
document.addEventListener('change', e => {
  if (e.target.type === 'checkbox')
    e.target.closest('.card').classList.toggle('approved', e.target.checked);
  save();
});
(function restore() {
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null'); } catch (e) {}
  if (!saved || saved.board_id !== data.board_id) return;
  const reset = [];
  if (saved.palette) {
    if (saved.palette.kind === 'custom') {
      customColors = (saved.palette.colors || []).map(c => c.hex);
      selectedPalette = saved.palette;
      renderCustom();
    } else {
      const current = (data.palette_directions || [])
        .find(d => d.id === saved.palette.id);
      if (current && current.hash === saved.palette.hash) {
        selectedPalette = {kind: 'direction', id: current.id, name: current.name,
          hash: current.hash, colors: current.colors};
      } else {
        reset.push('palette choice (direction changed)');
      }
    }
  }
  const savedShots = saved.shots || {};
  data.shots.forEach(shot => {
    const s = savedShots[shot.id];  // matched by shot id, never by position
    if (!s) return;
    if (s.shot_hash !== shot.hash) { reset.push(shot.id); return; }
    const box = shotInput(shot.id), note = shotNote(shot.id);
    box.checked = !!s.approved;
    box.closest('.card').classList.toggle('approved', box.checked);
    note.value = s.change || '';
  });
  markSelectedPalette();
  if (saved.board_hash !== data.board_hash || reset.length) {
    const notice = document.getElementById('notice');
    notice.style.display = 'block';
    notice.textContent = 'This board changed since your saved decisions' +
      (reset.length ? '; reset because they changed: ' + reset.join(', ') : '') +
      '. Unchanged shots kept their decisions.';
  }
})();
save();
function paletteLines(p) {
  if (!p) return ['Palette: not picked yet'];
  return ['Palette: ' + p.name + (p.kind === 'custom' ? ' (custom)' : '')]
    .concat(p.colors.map(c => '  ' + c.hex + ' — ' + c.share + '%' +
      (c.role ? ' — ' + c.role : '')));
}
function rejectedLines(d) {
  if (!d.rejected_palette_directions.length) return [];
  return ['Rejected palette directions (do not use):'].concat(
    d.rejected_palette_directions.map(r => '  ' + r.name + ': ' +
      r.colors.map(c => c.hex + ' ' + c.share + '%' +
        (c.role ? ' (' + c.role + ')' : '')).join(', ')));
}
function shotContractLines(s, i) {
  return [
    (i + 1) + '. [' + s.id + '] ' + s.name + ' — ' +
      (s.duration_frames == null ? 'duration not set'
        : s.duration_frames + ' frames, ' + s.duration_seconds + 's' +
          ' (frames ' + s.start_frames + '–' + s.end_frames + ', ' +
          s.start_seconds + 's–' + s.end_seconds + 's)'),
    '   Framing: ' + (s.framing || '—') + ' · Camera: ' + (s.camera || '—'),
    '   Action: ' + (s.action || '—'),
    '   On-screen text: ' + (s.text ? JSON.stringify(s.text) : 'none'),
    '   Sound: ' + (s.sound || '—') + ' · Source: ' + (s.source || '—') +
      (s.image ? ' · Image: ' + s.image : '')
  ];
}
let panelState = {text: '', json: '', gotoEl: null};
async function copyText(text) {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch (e) {}
  try {  // fallback for preview webviews without the async clipboard API
    const ta = document.getElementById('handoff-text');
    ta.focus(); ta.select();
    const ok = document.execCommand && document.execCommand('copy');
    ta.setSelectionRange(0, 0); ta.scrollTop = 0; ta.blur();
    if (ok) return true;
  } catch (e) {}
  return false;
}
async function showPanel(opts) {
  // Fixed overlay panel: always visible in the chat preview, unlike a
  // block below the footer that scrollIntoView may never reveal.
  panelState = {text: opts.text || '', json: opts.json || '',
                gotoEl: opts.gotoEl || null};
  document.getElementById('handoff-card')
    .classList.toggle('warn', !!opts.warn);
  document.getElementById('handoff-title').textContent = opts.title;
  document.getElementById('handoff-intro').innerHTML = opts.intro;
  document.getElementById('handoff-text').value = panelState.text;
  document.getElementById('handoff-goto').style.display =
    panelState.gotoEl ? '' : 'none';
  document.getElementById('handoff').style.display = 'flex';
  const statusEl = document.getElementById('handoff-copy-status');
  if (!opts.copy) { statusEl.textContent = ''; return; }
  statusEl.textContent = 'در حال کپی… / Copying…';
  const copied = await copyText(panelState.text);
  statusEl.textContent = copied
    ? '✅ کپی شد! حالا برگرد به چت و همین متن را برای جارویس پیست کن. / Copied — paste this text back into the chat to Jarvis.'
    : '⚠️ Copy failed — متن زیر انتخاب شده؛ دستی کپی‌اش کن و در چت برای جارویس پیست کن. / Copy it manually and paste it into the chat to Jarvis.';
  document.getElementById('status').textContent = statusEl.textContent;
  // If this board ever runs inside a Muse widget bridge, stash the
  // decisions there too. It does not message the model, so the paste
  // instruction above still stands.
  try {
    if (window.hatchWidget && window.hatchWidget.setState)
      window.hatchWidget.setState({storyboard_decisions: opts.decisions || null});
  } catch (e) {}
}
function highlightMissing(d) {
  document.querySelectorAll('.needs-attention')
    .forEach(el => el.classList.remove('needs-attention'));
  let first = null;
  if (!d.palette) {
    document.querySelectorAll('#palette .direction').forEach(el => {
      el.classList.add('needs-attention'); first = first || el;
    });
  }
  d.shots.filter(s => !s.approved && !s.change).forEach(s => {
    const card = document.querySelector(`.card[data-shot-id="${CSS.escape(s.id)}"]`);
    if (card) { card.classList.add('needs-attention'); first = first || card; }
  });
  return first;
}
function missingPanel(title, items, d) {
  showPanel({
    warn: true, copy: false, gotoEl: highlightMissing(d),
    title: title,
    intro: '<span dir="rtl" lang="fa" style="display:block;text-align:right">هنوز این‌ها کامل نیست:</span>' +
      items.map(x => '• ' + esc(x)).join('<br>'),
    text: items.join('\n')
  });
}
function summaryLines(mode, d) {
  const changes = d.shots.filter(s => s.change);
  const undecided = d.shots.filter(s => !s.approved && !s.change);
  const lines = [
    mode === 'lock'
      ? '✅ Storyboard approved and locked. Start production with exactly this contract; do not change shots, order, text, palette or timing.'
      : '✏️ Storyboard changes requested. Do NOT start production. Revise the board as below, then show the revised board for a second approval.',
    'Board: ' + d.board_id + ' · version ' + d.board_version + ' · hash ' + d.board_hash,
    'Title: ' + d.title,
    'Format: ' + d.format.width + '×' + d.format.height + ' · ' + d.format.fps +
      ' fps · total ' + d.total_frames + ' frames · ' + d.total_seconds + 's'
  ].concat(paletteLines(d.palette), rejectedLines(d));
  if (changes.length) lines.push('Changes requested (' + changes.length + '):',
    ...changes.map(s => '  - [' + s.id + '] ' + s.name + ': ' + s.change));
  if (undecided.length) lines.push('Undecided shots (no approval, no note): ' +
    undecided.map(s => s.id).join(', '));
  lines.push('Shots:');
  d.shots.forEach((s, i) => {
    lines.push(...shotContractLines(s, i));
    lines.push(s.change ? '   CHANGE REQUESTED: ' + s.change
      : s.approved ? '   Approved as shown — keep unchanged.'
      : '   Not decided yet.');
  });
  if (mode !== 'lock') lines.push('Apply only the requested changes, bump the board version, and re-show the full board (changed shots will need fresh approval).');
  return lines.join('\n');
}
function handoffText(mode, d) {
  return summaryLines(mode, d) + '\n\nDecisions JSON:\n```json\n' +
    JSON.stringify(d, null, 2) + '\n```';
}
function safe(fn) {
  return () => {
    try { fn(); } catch (e) {
      showPanel({warn: true, copy: false,
        title: '⚠️ خطا / Something went wrong',
        intro: 'این دکمه به خطا خورد؛ متن خطا را برای جارویس بفرست. / Send this error to Jarvis.',
        text: String((e && e.stack) || e)});
    }
  };
}
document.getElementById('approve-all').onclick = safe(() => {
  data.shots.forEach(shot => {
    const box = shotInput(shot.id);
    box.checked = true;
    box.closest('.card').classList.add('approved');
  });
  save();
  document.getElementById('status').textContent +=
    ' · همه شات‌ها تأیید شدند ✓ / all shots approved';
});
document.getElementById('lock').onclick = safe(() => {
  const d = decisions();
  const undecided = d.shots.filter(s => !s.approved && !s.change);
  const changes = d.shots.filter(s => s.change);
  const missing = [];
  if (!d.palette) missing.push('پالت رنگ را انتخاب کن (یکی از کارت‌های بالای صفحه) / Pick a palette direction at the top');
  if (undecided.length) missing.push('این شات‌ها هنوز تیک تأیید ندارند: ' +
    undecided.map(s => s.name + ' [' + s.id + ']').join('، ') +
    ' / Approve every shot (or use Approve all)');
  if (changes.length) missing.push('برای ' + changes.length +
    ' شات اصلاح نوشته‌ای (' + changes.map(s => s.id).join(', ') +
    ')؛ قفل نمی‌شود — «ارسال اصلاحات» را بزن. / Change notes exist, so use Send changes instead of Lock');
  if (missing.length) {
    missingPanel('🔒 هنوز نمی‌شود قفل کرد / Cannot lock yet', missing, d);
    return;
  }
  showPanel({
    copy: true, decisions: d, json: JSON.stringify(d, null, 2),
    title: '✅ استوری‌بورد قفل شد / Storyboard locked',
    intro: '<span dir="rtl" lang="fa" style="display:block;text-align:right">تولید با همین قرارداد شروع می‌شود. این صفحه خودش به جارویس وصل نیست، پس متن کپی‌شده را در چت پیست کن تا تولید شروع شود.</span>Production starts from this exact contract. This page cannot reach Jarvis by itself, so paste the copied text into the chat.',
    text: handoffText('lock', d)
  });
});
document.getElementById('send-changes').onclick = safe(() => {
  const d = decisions();
  const changes = d.shots.filter(s => s.change);
  if (!changes.length) {
    missingPanel('✏️ هنوز اصلاحی نوشته نشده / No change notes yet',
      ['زیر شاتی که می‌خواهی عوض شود اصلاحت را بنویس، بعد «ارسال اصلاحات» را بزن. اگر همه‌چیز تأیید است، «قفل و شروع تولید» را بزن. / Write a change under a shot first, or lock if everything is approved.'],
      d);
    return;
  }
  showPanel({
    copy: true, decisions: d, json: JSON.stringify(d, null, 2),
    title: '✅ اصلاحات آماده ارسال است / Changes ready to send',
    intro: '<span dir="rtl" lang="fa" style="display:block;text-align:right">متن زیر خلاصه اصلاحات + JSON تصمیم‌هاست. این صفحه خودش به جارویس وصل نیست، پس متن کپی‌شده را در چت پیست کن تا مستقیم به جارویس برسد و نسخه اصلاح‌شده را دوباره نشانت بدهد؛ تولید هنوز شروع نمی‌شود.</span>Paste the copied text into the chat so it reaches Jarvis directly; production does not start yet.',
    text: handoffText('changes', d)
  });
});
document.getElementById('export').onclick = safe(() => {
  const d = decisions();
  const json = JSON.stringify(d, null, 2);
  downloadJSON(json);
  showPanel({
    copy: true, decisions: d, json: json,
    title: '📄 تصمیم‌ها (JSON) / Decisions JSON',
    intro: '<span dir="rtl" lang="fa" style="display:block;text-align:right">فایل JSON دانلود شد و متن هم کپی شد؛ می‌توانی در چت پیستش کنی.</span>The JSON file downloaded and the text was copied; you can paste it into the chat.',
    text: json
  });
});
function downloadJSON(json) {
  const blob = new Blob([json], {type: 'application/json'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'storyboard-decisions.json';
  document.body.appendChild(a);
  a.click();
  a.remove();
}
document.getElementById('handoff-copy').onclick = safe(async () => {
  const copied = await copyText(panelState.text);
  document.getElementById('handoff-copy-status').textContent = copied
    ? '✅ کپی شد! در چت برای جارویس پیست کن. / Copied — paste it into the chat to Jarvis.'
    : '⚠️ Copy failed — متن را دستی انتخاب و کپی کن. / Select and copy the text manually.';
});
document.getElementById('handoff-download').onclick = safe(() => {
  downloadJSON(panelState.json || panelState.text);
  document.getElementById('handoff-copy-status').textContent =
    '📄 فایل JSON دانلود شد. / JSON downloaded.';
});
document.getElementById('handoff-close').onclick = () => {
  document.getElementById('handoff').style.display = 'none';
};
document.getElementById('handoff-goto').onclick = () => {
  document.getElementById('handoff').style.display = 'none';
  if (panelState.gotoEl)
    panelState.gotoEl.scrollIntoView({behavior: 'smooth', block: 'center'});
};
</script></body></html>
"""


if __name__ == "__main__":
    raise SystemExit(cli_guard(main))
