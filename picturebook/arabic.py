"""The Arabic words of the picture book as brush strokes, in the order a hand writes them.

The Elif-Ba engine knows how: it thins a word (Scheherazade, so every letter keeps its true
joined shape) to its centre line and follows waypoints over it. ``ORDER`` gives the waypoints
on a 0-10 grid over the word's body, right to left, stems from the top (the rules and their
sources are in ``elifba/data/stroke_order.md``); the dots and then the harakat follow by
themselves. A new word needs an entry here; look at ``--check`` before using it.

    python -m picturebook.arabic            # -> picturebook/data/arabic.json (committed)
    python -m picturebook.arabic --check    # and output/picturebook/arabic_check.png, strokes numbered
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "arabic.json"
SIZE = 400

ORDER = {
    # b: the tooth down, on to y's tooth, up into t's bowl
    "بَيْت": [[[9.9, 0], [9.9, 5], [9, 8.5], [8, 5], [7.9, 8.5], [6.7, 8.5], [5.6, 5.5], [5.4, 8.5], [2.5, 10], [0, 6], [0.4, 0.3]]],
    # t, f's head up its right side and round, to the joint; the alif from the top; then h's
    # head from its left hook, back and down, and the ta marbuta from its top round its loop
    "تُفَّاحَة": [[[9.9, 5], [9.95, 8], [9, 10], [8.1, 9.3], [8.8, 7], [8.3, 4.3], [7.55, 7], [7.9, 9], [7, 10], [6.4, 8.5]],
               [[6.15, 0], [6.2, 5], [6.35, 9]],
               [[1.9, 6.6], [2.7, 5.6], [5.2, 6.9], [3.7, 7.6], [1.7, 10], [1.15, 8], [0.95, 3.6], [0.1, 8], [0.4, 9.2], [0.9, 8.4]]],
    # q's head counter-clockwise from its right side; t's stem from the top, its loop from the foot
    "قِطَّة": [[[9.8, 5], [9.2, 3.2], [8.5, 5], [8.8, 6.2], [9.8, 6], [10, 7], [9, 8.5], [7, 8.5]],
             [[3.8, 0], [4.1, 4], [3.9, 7.5]],
             [[4, 7.8], [5, 5.5], [6.3, 4.2], [7, 5.5], [6.5, 7.8], [4, 8.5], [3.5, 8.8], [3.3, 10], [3.5, 8.7], [2.2, 8.5], [1.7, 7],
              [1.4, 3.7], [0.2, 6.5], [0.1, 7.7], [1, 7.6], [1.5, 7.5]]],
    # m's head round, s's teeth, the joint up to j; j's head from its left hook; d from the top
    "مَسْجِد": [[[9.95, 6.5], [9.7, 4.5], [9.3, 6.5], [9.7, 8.3], [9.95, 6.5], [9.7, 8.3], [8.5, 9.5], [8, 6.5], [7.9, 9], [7.3, 6.5], [7.2, 9],
               [6.2, 6.8], [6.1, 9.3], [5, 9.6], [4.2, 8.5], [4.5, 6.3]],
              [[2.3, 5.2], [3, 3.5], [5.1, 5.8], [3.8, 6.8], [2.3, 9.5], [1.6, 8.5]],
              [[1.3, 0.5], [1.5, 5], [1.4, 8], [0.5, 9.8], [0, 8]]],
}


def build() -> dict:
    from elifba.render import open_page
    from elifba.storyboard import episode
    pw, browser, page = open_page(episode("harekeler"))
    try:
        got = {w: page.evaluate("([w, s, z]) => window.__write(w, s, z)", [w, spec, SIZE]) for w, spec in ORDER.items()}
        if "--check" in sys.argv:
            page.evaluate(CHECK, list(got.items()))
            out = ROOT.parent / "output" / "picturebook" / "arabic_check.png"
            page.locator("#check").screenshot(path=str(out))
    finally:
        browser.close()
        pw.stop()
    for q in got.values():
        for s in q["strokes"]:
            s["path"] = [[round(v, 1) for v in p[:3]] + [int(bool(p[3]))] for p in s["path"]]
    return got


CHECK = """(words) => { const c = document.createElement('canvas'); c.id = 'check'; c.width = 1900; c.height = 1060;
 c.style = 'position:fixed;left:0;top:0;z-index:99'; document.body.appendChild(c); const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 1900, 1060);
 words.forEach(([w, q], i) => { const k = Math.min(900 / q.w, 500 / q.h); g.save(); g.translate(20 + (i % 2) * 950, 10 + (i >> 1) * 530); g.scale(k, k);
  g.font = `700 ${q.size}px Scheherazade`; g.direction = 'rtl'; g.textAlign = 'left'; g.fillStyle = '#d5dce8'; g.fillText(w, q.ox, q.oy); g.direction = 'ltr';
  q.strokes.forEach((s, n) => { const L = s.path.length, col = s.kind === 'body' ? `hsl(${n * 95},75%,42%)` : '#888'; g.lineWidth = 5; g.strokeStyle = col;
   for (let j = 1; j < L; j++) { if (s.path[j][3]) continue; g.globalAlpha = 0.25 + 0.75 * j / L; g.beginPath(); g.moveTo(s.path[j-1][0], s.path[j-1][1]); g.lineTo(s.path[j][0], s.path[j][1]); g.stroke(); }
   g.globalAlpha = 1; g.fillStyle = '#c00'; g.beginPath(); g.arc(s.path[0][0], s.path[0][1], 9, 0, 7); g.fill(); g.fillStyle = '#000'; g.font = '30px sans-serif'; g.fillText(n + 1, s.path[0][0] + 10, s.path[0][1] - 8);
   if (s.kind === 'body') for (let j = 40; j < L; j += 45) { const a = s.path[j-6], b = s.path[j], th = Math.atan2(b[1]-a[1], b[0]-a[0]); g.fillStyle = col; g.beginPath(); g.moveTo(b[0] + 14*Math.cos(th), b[1] + 14*Math.sin(th)); g.lineTo(b[0] + 9*Math.cos(th+2.3), b[1] + 9*Math.sin(th+2.3)); g.lineTo(b[0] + 9*Math.cos(th-2.3), b[1] + 9*Math.sin(th-2.3)); g.fill(); } });
  g.restore(); }); }"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    got = build()
    DATA.parent.mkdir(parents=True, exist_ok=True)
    DATA.write_text(json.dumps(got, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for w, q in got.items():
        print(re.sub("[\u064b-\u0652]", "", w), [s["kind"] for s in q["strokes"]], "missed:", q["missed"])
