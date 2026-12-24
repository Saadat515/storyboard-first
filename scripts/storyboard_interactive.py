#!/usr/bin/env python3
"""Generate an interactive storyboard approval page.

Usage: storyboard_interactive.py <storyboard.json> <output.html>
Input: {"title": "...", "palette_directions": [{"name": "...", "feeling": "...",
"colors": [{"hex": "#B8CCD3", "share": 28, "role": "base"}]}],
"shots": [{"name": "shot01", "time": "0-5s", "action": "...", "text": "...",
"image": "path/or/url"}]}
Each shot gets an approve checkbox and a change-notes box. The page exports
all decisions as JSON the model can read back.
"""
import base64
import io
import json
import sys
from pathlib import Path


def image_src(path):
    if not path:
        return ""
    if path.startswith(("http://", "https://", "data:")):
        return path
    p = Path(path)
    if not p.exists():
        return ""
    try:
        from PIL import Image
        img = Image.open(p).convert("RGB")
        img.thumbnail((540, 675))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=82)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
                ".webp": "image/webp"}.get(p.suffix.lower(), "image/jpeg")
        return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    data = json.load(open(sys.argv[1]))
    for shot in data["shots"]:
        shot["src"] = image_src(shot.get("image", ""))
    payload = json.dumps(data, ensure_ascii=False)
    html = TEMPLATE.replace("__DATA__", payload)
    Path(sys.argv[2]).write_text(html, encoding="utf-8")
    print(f"wrote {sys.argv[2]} with {len(data['shots'])} interactive panels")
    return 0


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Storyboard approval</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#111;color:#eee}
header{padding:20px 24px}h1{margin:0 0 6px;font-size:22px}
.sub{color:#aaa;font-size:14px}
.palette{display:flex;gap:16px;flex-wrap:wrap;padding:0 24px 8px}
.direction{border:2px solid #333;border-radius:14px;padding:14px;cursor:pointer;min-width:260px;flex:1}
.direction.selected{border-color:#ff6b35}
.swatches{display:flex;height:44px;border-radius:8px;overflow:hidden;margin:10px 0}
.swatches div{height:100%}
.hexes{font-size:12px;color:#bbb;line-height:1.7}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px;padding:24px}
.card{background:#1b1b1b;border:2px solid #2c2c2c;border-radius:16px;overflow:hidden}
.card.approved{border-color:#3fae5a}
.card img{width:100%;aspect-ratio:4/5;object-fit:cover;display:block;background:#222}
.placeholder{aspect-ratio:4/5;display:flex;align-items:center;justify-content:center;color:#888}
.body{padding:14px}
.meta{font-size:13px;color:#aaa}
.action{margin:8px 0;font-size:14px}
.text{font-size:13px;color:#ffb59d}
label.approve{display:flex;gap:8px;align-items:center;margin:12px 0 8px;font-size:15px;cursor:pointer}
input[type=checkbox]{width:20px;height:20px;accent-color:#3fae5a}
textarea{width:100%;box-sizing:border-box;min-height:64px;border-radius:10px;border:1px solid #444;background:#111;color:#eee;padding:10px;font:inherit;font-size:14px}
footer{position:sticky;bottom:0;background:#111;border-top:1px solid #333;padding:14px 24px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
button{background:#ff6b35;color:#fff;border:0;border-radius:999px;padding:12px 22px;font-size:15px;cursor:pointer}
button.secondary{background:#333}
#status{color:#aaa;font-size:14px}
</style></head><body>
<header><h1 id="title"></h1><div class="sub">Pick a palette, approve each shot or write the change under it, then export your decisions.</div></header>
<div class="palette" id="palette"></div>
<div class="grid" id="grid"></div>
<footer>
<button id="final">Final approval — start production</button>
<button class="secondary" id="export">Export decisions (JSON)</button>
<span id="status"></span>
</footer>
<div id="handoff" style="display:none;padding:0 24px 90px">
<p><strong>Storyboard locked.</strong> This page cannot reach the model by itself, so paste the text below back into your chat with the model. It tells the model to start production with your changes applied.</p>
<textarea id="handoff-text" style="min-height:180px" readonly></textarea>
</div>
<script>
const data = __DATA__;
let selectedPalette = null;
document.getElementById('title').textContent = data.title || 'Storyboard';
const paletteEl = document.getElementById('palette');
(data.palette_directions || []).forEach((d, i) => {
  const el = document.createElement('div');
  el.className = 'direction';
  el.innerHTML = `<strong>${d.name}</strong><div class="meta">${d.feeling || ''}</div>` +
    `<div class="swatches">${d.colors.map(c => `<div style="background:${c.hex};width:${c.share || 10}%"></div>`).join('')}</div>` +
    `<div class="hexes">${d.colors.map(c => `${c.hex} ${c.role || ''}`).join('<br>')}</div>`;
  el.onclick = () => {
    selectedPalette = d.name;
    document.querySelectorAll('.direction').forEach(x => x.classList.remove('selected'));
    el.classList.add('selected');
    save();
  };
  paletteEl.appendChild(el);
});
const grid = document.getElementById('grid');
data.shots.forEach((shot, i) => {
  const card = document.createElement('div');
  card.className = 'card';
  card.innerHTML =
    (shot.src ? `<img src="${shot.src}">` : `<div class="placeholder">${shot.name}</div>`) +
    `<div class="body"><strong>${i + 1}. ${shot.name}</strong> <span class="meta">${shot.time || ''}</span>` +
    `<div class="action">${shot.action || ''}</div>` +
    `<div class="text">${shot.text ? 'TEXT: ' + shot.text : 'no text'}</div>` +
    `<label class="approve"><input type="checkbox" data-i="${i}"> Approve this shot</label>` +
    `<textarea data-i="${i}" placeholder="Change for this shot: framing, text, order, cut it..."></textarea></div>`;
  grid.appendChild(card);
});
function decisions() {
  return {
    title: data.title,
    palette: selectedPalette,
    shots: data.shots.map((shot, i) => ({
      name: shot.name,
      approved: document.querySelector(`input[data-i="${i}"]`).checked,
      change: document.querySelector(`textarea[data-i="${i}"]`).value.trim()
    }))
  };
}
function save() {
  localStorage.setItem('storyboard-decisions', JSON.stringify(decisions()));
  const d = decisions();
  const done = d.shots.filter(s => s.approved || s.change).length;
  document.getElementById('status').textContent =
    `${done}/${d.shots.length} shots decided` + (d.palette ? ` · palette: ${d.palette}` : ' · palette not picked');
}
document.addEventListener('input', save);
document.addEventListener('change', e => {
  if (e.target.type === 'checkbox')
    e.target.closest('.card').classList.toggle('approved', e.target.checked);
  save();
});
try {
  const saved = JSON.parse(localStorage.getItem('storyboard-decisions') || 'null');
  if (saved && saved.title === data.title) {
    selectedPalette = saved.palette;
    document.querySelectorAll('.direction').forEach((el, i) => {
      if ((data.palette_directions || [])[i]?.name === selectedPalette) el.classList.add('selected');
    });
    saved.shots.forEach((s, i) => {
      const box = document.querySelector(`input[data-i="${i}"]`);
      const note = document.querySelector(`textarea[data-i="${i}"]`);
      if (box) { box.checked = s.approved; box.closest('.card').classList.toggle('approved', s.approved); }
      if (note) note.value = s.change || '';
    });
  }
} catch (e) {}
save();
document.getElementById('export').onclick = () => {
  const blob = new Blob([JSON.stringify(decisions(), null, 2)], {type: 'application/json'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'storyboard-decisions.json';
  a.click();
};
document.getElementById('final').onclick = async () => {
  const d = decisions();
  const undecided = d.shots.filter(s => !s.approved && !s.change);
  if (!d.palette || undecided.length) {
    const missing = [];
    if (!d.palette) missing.push('palette not picked');
    if (undecided.length) missing.push(undecided.length + ' shot(s) undecided: ' +
      undecided.map(s => s.name).join(', '));
    document.getElementById('status').textContent = 'Not locked yet: ' + missing.join(' · ');
    return;
  }
  const lines = ['Storyboard approved. Start production with these decisions.',
    'Palette: ' + d.palette, 'Shots:'];
  d.shots.forEach(s => lines.push('- ' + s.name + ': ' +
    (s.change ? 'CHANGE — ' + s.change : 'approved as shown')));
  lines.push('Apply every change, keep approved shots unchanged, then continue the edit.');
  const text = lines.join('\n');
  document.getElementById('handoff-text').value = text;
  document.getElementById('handoff').style.display = 'block';
  try { await navigator.clipboard.writeText(text); } catch (e) {}
  document.getElementById('status').textContent =
    'Locked and copied. Paste it back to the model to start production.';
  document.getElementById('handoff').scrollIntoView({behavior: 'smooth'});
};
</script></body></html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
