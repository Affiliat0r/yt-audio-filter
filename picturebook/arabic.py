"""The Arabic words of the picture book as brush strokes, in the order a hand writes them.

The Elif-Ba engine knows how: it thins a word (Scheherazade, so every letter keeps its true
joined shape) to its centre line and follows waypoints over it. ``ORDER`` gives the waypoints
on a 0-10 grid over the word's body, right to left, stems from the top (the rules and their
sources are in ``elifba/data/stroke_order.md``); the dots and then the harakat follow by
themselves. A new word needs an entry here; look at ``--check`` before using it.

    python -m picturebook.arabic            # -> picturebook/data/arabic.json (committed)
    python -m picturebook.arabic --check    # and output/picturebook/arabic_check_*.png, strokes numbered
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
    # b into the alif's foot, the alif from the top, b on its own
    "بَاب": [[[9.8, 4.5], [9.95, 7.5], [9, 9.6], [8, 9.4], [7.7, 8.5]], [[7.6, 0], [7.55, 4], [7.7, 8.8]],
            [[5.75, 4], [5.95, 7], [5, 9.3], [2, 10], [0.1, 8.3], [0.35, 5.3]]],
    # k: the arm from its top, down the slant, on along the line into r; then s and y's bowl
    "كُرْسِيّ": [[[10, 0], [7.85, 2.4], [8.2, 4], [8.9, 5.5], [8.3, 6.5], [7.2, 6.5], [6.95, 5.6], [7.05, 7.2], [6.4, 9.4], [5.4, 9.7]],
               [[5.5, 3.8], [5.6, 5.5], [5.2, 6.1], [4.8, 4.7], [4.7, 6], [4.2, 6.5], [3.75, 5.4], [3.6, 6.4], [2.3, 6.6], [1.6, 7.5],
                [2.4, 8.3], [2.2, 9.5], [1, 10], [0, 8.5], [0.35, 6.4]]],
    "كِتَاب": [[[10, 0], [7.6, 3.5], [7.9, 5.3], [8.8, 8], [8, 9.5], [6.8, 9.5], [6.55, 8], [6.4, 9.5], [5.6, 10], [5, 8.8]],
             [[4.95, 0.8], [4.95, 5], [5.05, 8.9]],
             [[3.75, 4.5], [3.95, 7], [3.2, 9], [1.3, 10], [0.05, 8], [0.3, 5.8]]],
    # a round h or ta marbuta on its own goes clockwise from its top (stroke_order.md)
    "كُرَة": [[[10, 0], [6.2, 2.6], [6.6, 4.2], [8.1, 5.8], [7.3, 6.7], [5, 6.7], [4.7, 5.8], [4.8, 7.5], [3.6, 9.6], [1.9, 9.9]],
            [[0.8, 3.7], [1.6, 4.8], [1.7, 6], [0.7, 6.8], [0.1, 5.5], [0.8, 3.7]]],
    "سَيَّارَة": [[[9.9, 3.3], [9.95, 5], [9.4, 6], [9.1, 4.4], [8.9, 6], [8.2, 6.5], [7.8, 5.2], [7.6, 6.3], [6.8, 6.5], [6.25, 5.2],
                [6.1, 6.4], [5.1, 6.5], [4.7, 5.8]], [[4.5, 0], [4.5, 3.5], [4.65, 5.8]], [[3.1, 4.7], [3.4, 7], [2.8, 9.2], [1.4, 9.8]],
               [[0.6, 3.3], [1.1, 4.2], [1.3, 5.5], [0.6, 6.5], [0.1, 5], [0.6, 3.3]]],
    "خُبْز": [[[6.05, 0.9], [6.9, 0], [8.5, 1], [10, 1.3], [8.3, 1.5], [6.5, 4], [5.2, 4.5], [4.9, 2.7], [4.7, 4.3], [3.3, 4.4],
              [2.55, 3], [2.75, 5], [2.1, 8.3], [0.1, 9.9]]],
    "حَلِيب": [[[7.3, 6.2], [8, 4.9], [10, 6.7], [8.7, 7.2], [7.5, 9.2], [6.7, 9.2]],
             [[6.4, 0], [6.4, 5], [6.35, 8.5], [5.6, 9.3], [5.25, 7.8], [5.1, 9.3], [4.2, 9.4], [3.7, 8], [3.5, 9.3], [1.5, 10], [0.05, 8], [0.3, 5.4]]],
    # d's loop from its joint, up and round; the notch under the line; its tooth; the ta marbuta
    "بَيْضَة": [[[9.8, 0.8], [9.95, 4], [9.2, 7.3], [8.3, 5], [8.1, 7.3], [6.6, 7.4]],
              [[4.4, 6.6], [5.2, 2.5], [6.2, 0.9], [6.6, 2.8], [6.2, 5.5], [5.5, 7.2], [4.3, 7.5], [3.9, 8], [3.8, 10], [3.9, 7.8],
               [3.3, 7], [3, 5], [2.8, 7], [1.9, 7.5], [1.3, 5], [1.05, 0.2], [0.2, 4], [0.1, 5.7], [0.9, 5.7]]],
    "تَمْرَة": [[[9.85, 0.3], [9.95, 3], [9, 4.8], [8, 4.3], [7.4, 2.8], [6.9, 1.8], [6.4, 3], [6.8, 4.6], [7.3, 5], [6.8, 4.6],
               [5.8, 4.6], [4.6, 4.5], [4.15, 3.5], [4.35, 5.7], [3.6, 8.7], [1.8, 9.9]],
              [[0.7, 0.3], [1.3, 1.9], [1.5, 3.8], [0.7, 4.9], [0.1, 2.8], [0.7, 0.3]]],
    # the r at the end widens the grid: these are read off a grid without it, and scaled
    "عُصْفُور": [[(0.821 * x + 1.79, y) for x, y in part] for part in [
        [(9.65, 0.6), (9, 0), (8.3, 1.9), (8.5, 3.5), (10, 2.9), (8.8, 4.6), (8, 5.6), (7.2, 5.7)],
        [(5.6, 4.9), (6.3, 2.2), (7.1, 1.3), (7.4, 2.8), (7, 4.6), (6.5, 5.6), (5.6, 5.8), (5.3, 7.6), (5.4, 5.9), (4.95, 5.4), (4.75, 4),
         (4.5, 5.7), (3.8, 5.8), (3.2, 5.2), (3.65, 3), (3.3, 0.9), (2.75, 2.6), (2.9, 4.7), (2.5, 5.6), (1.9, 5.6), (1.7, 3.5), (1.35, 2),
         (0.95, 4), (1.2, 5.5), (1.65, 6), (1.4, 7.8), (0.8, 9.6), (0, 9.8)],
        [(-0.65, 3), (-0.4, 6.5), (-1, 8.9), (-2.1, 9.8)]]],
    "سَمَكَة": [[[9.95, 6.2], [9.95, 8], [9.5, 9.6], [9.25, 7.6], [9.1, 9.3], [8.5, 10], [8.1, 8.5], [7.9, 9.7], [6.9, 10], [6.3, 8.3],
               [5.9, 7.5], [5.4, 8.6], [5.7, 9.7], [6.15, 10], [5.7, 9.7], [5, 9.9], [4.5, 9.8], [3.5, 8], [3, 6.9]],
              [[4.25, 0.4], [2, 3.8], [2.2, 5.3], [2.9, 6.7], [3, 8.6], [2.4, 9.9], [1.3, 9.8], [0.95, 8], [0.85, 5], [0.1, 8.6], [0.2, 9.6], [0.8, 8.9]]],
    "خَرُوف": [[[7.6, 3.1], [8.3, 2.2], [10, 3.5], [8.8, 4], [7.8, 5.7], [7.1, 5.7], [6.9, 5], [7.1, 6.7], [6.4, 9.2], [5.3, 9.8]],
             [[5.1, 4.3], [4.85, 2.8], [4.5, 4.3], [4.7, 5.6], [5.2, 5.4], [5.1, 7.3], [4.3, 9.8], [3.5, 9.5]],
             [[3.5, 1.3], [3.15, 0], [2.8, 1.3], [3, 2.4], [3.55, 2.2], [3.6, 3.8], [2.5, 5.4], [1, 5.9], [0.05, 4.4], [0.25, 2.4]]],
    # the alif stands taller than the rest: the grid without it, scaled
    "فَرَاشَة": [[(x, 0.735 * (y + 3.6)) for x, y in part] for part in [
        [(9.9, 1.8), (9.5, -0.6), (9, 1), (9.3, 3), (9.9, 2.8), (10, 4), (9.3, 5.3), (8.5, 5.2), (8.1, 4), (8.25, 6), (7.6, 8.8), (6.3, 9.8)],
        [(5.9, -3.6), (5.8, 0), (5.95, 5.5)],
        [(4.7, 0.9), (4.8, 3), (4.3, 4.7), (3.9, 2.3), (3.8, 4.4), (3, 5.3), (2.65, 3.4), (2.4, 5), (1.6, 5.3), (1.1, 3.5), (0.95, 0),
         (0.2, 3), (0.15, 4.3), (0.85, 4)]]],
    "فَانُوس": [[[9.85, 3.6], [9.5, 2], [9.1, 3.6], [9.4, 4.8], [9.9, 4.7], [10, 5.3], [9.2, 6.4], [8.3, 6.2]], [[8.1, 0], [8.1, 3], [8.2, 6]],
              [[6.95, 3.2], [7.1, 5], [6.5, 6.2], [5.8, 6.2], [5.7, 4.8], [5.4, 3.8], [5, 5.3], [5.2, 6.4], [5.7, 6.6], [5.5, 8], [4.8, 9.8], [3.95, 9.6]],
              [[3.95, 3.3], [4.05, 5], [3.6, 6], [3.25, 4.4], [3.15, 5.7], [2.6, 6.4], [2.3, 5.3], [2.3, 7.5], [1.7, 9.4], [0.7, 10], [0.05, 8.5], [0.3, 6.8]]],
    "نَخْلَة": [[[9.8, 4.8], [9.95, 7.7], [9.4, 9.5], [8, 9.7], [7.15, 9], [7.3, 7.4]], [[4.35, 6.6], [5.1, 4.9], [8.3, 7.1], [6.3, 7.6], [4.9, 9.5], [3.7, 9.9], [3.3, 8.8]],
              [[3.1, 0], [3.1, 5], [3.15, 9], [2.3, 9.9], [1.6, 9.5], [1.3, 7], [1.15, 3.6], [0.1, 8], [0.3, 9], [1.1, 8.6]]],
    "قَمَر": [[[9.7, 1.8], [9.2, 0], [8.5, 1.4], [8.8, 3], [9.6, 2.9], [9.95, 3.5], [9.2, 5], [7.8, 5], [6.7, 4], [6.3, 3], [5.9, 2.2], [5.4, 3.4],
              [5.7, 4.6], [6.3, 5.4], [5.7, 4.7], [4.8, 5], [3.2, 5], [2.7, 3.9], [2.9, 6], [2.2, 8.7], [0.1, 9.9]]],
}


def build() -> dict:
    from elifba.render import open_page
    from elifba.storyboard import episode
    pw, browser, page = open_page(episode("harekeler"))
    try:
        got = {w: page.evaluate("([w, s, z]) => window.__write(w, s, z)", [w, spec, SIZE]) for w, spec in ORDER.items()}
        if "--check" in sys.argv:
            for k in range(0, len(got), 6):
                page.evaluate(CHECK, list(got.items())[k:k + 6])
                page.locator("#check").screenshot(path=str(ROOT.parent / "output" / "picturebook" / f"arabic_check_{k // 6}.png"))
    finally:
        browser.close()
        pw.stop()
    for q in got.values():
        for s in q["strokes"]:
            s["path"] = [[round(v, 1) for v in p[:3]] + [int(bool(p[3]))] for p in s["path"]]
    return got


CHECK = """(words) => { document.getElementById('check')?.remove(); const c = document.createElement('canvas'); c.id = 'check'; c.width = 1900; c.height = 1060;
 c.style = 'position:fixed;left:0;top:0;z-index:99'; document.body.appendChild(c); const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 1900, 1060);
 words.forEach(([w, q], i) => { const k = Math.min(600 / q.w, 500 / q.h); g.save(); g.translate(15 + (i % 3) * 632, 10 + (i / 3 | 0) * 530); g.scale(k, k);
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
