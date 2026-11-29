"""Burn the Arabic of each ayah, with its English translation beneath, into the
finished Surah Nuh film (the owner's request before the upload, 2026-11-29:
"Naskh calligraphy, white, translation beneath", then "premium").

    python -m nuh.ayat stills 10,85,250      # full frames with the text, to check the look
    python -m nuh.ayat burn [--preview 45]   # -> output/nuh/surah_nuh_leaf_ayat.mp4 (or a preview)

The text is Tanzil's Uthmani script and Sahih International (api.alquran.cloud),
set in Amiri Quran, a Naskh face made for the mushaf, white over the dark trees
at the bottom of the frame. The timings in ``data/ayat_taleb.json`` come from
faster-whisper (medium, Arabic) word timestamps aligned to the Uthmani text:
224 of 226 words matched, every ayah's first word among them; the rest are
interpolated. Ahmed Taleb starts at ayah 1 with no basmala, so none is shown.

The text layer is drawn like Elif-Ba's engine: ``seek(t)`` in a page sets every
element as a pure function of time. What it draws:

* each ayah rises in with a soft blur and fades out in the reciter's pause;
* its words light up one by one as they are recited (unread words dimmed), the
  word being said with a faint warm glow;
* a gold hairline with a small diamond between Arabic and English, drawn out
  as the ayah appears, and the ayah's number in Amiri Quran's gold ornament;
* the English a beat after the Arabic;
* a soft dark scrim at the bottom, constant through the recitation, so the
  text reads on every frame without boxes.

Frames are rendered only when the drawn state changes (states are quantised),
then laid out as an ffconcat sequence and overlaid on the film.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(__file__).resolve().parent / "data" / "ayat_taleb.json"
OUT = ROOT / "output" / "nuh"
FILM = OUT / "surah_nuh_leaf_1080p_small.mp4"
WORK = OUT / "ayat"
FRAMES = WORK / "layer"

W, H = 1920, 1080
BAND_H = 500            # the text layer covers the bottom of the frame, where the trees are dark
FPS = 24
LEAD = 0.55             # an ayah begins to appear this long before its first word
TAIL = 1.8              # the last ayah stays this long after the recitation ends
FONTS = Path("C:/Windows/Fonts")

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: "AmiriQuran"; src: url("%(quran)s"); }
@font-face { font-family: "AmiriLatin"; src: url("%(latin)s"); }
html, body { margin: 0; background: transparent; overflow: hidden; }
#band { position: relative; width: %(w)dpx; height: %(h)dpx; }
#scrim { position: absolute; inset: 0;
         background: linear-gradient(to bottom, rgba(4,8,16,0) 0%%, rgba(4,8,16,.28) 45%%, rgba(4,8,16,.55) 100%%); }
#card { position: absolute; inset: 0; display: flex; flex-direction: column;
        justify-content: flex-end; align-items: center; padding-bottom: 54px; box-sizing: border-box; }
#ar { font-family: "AmiriQuran"; direction: rtl; color: #fff; font-size: 56px; line-height: 1.85;
      max-width: 1600px; text-align: center; text-wrap: balance; }
#ar span.w { text-shadow: 0 0 14px rgba(0,0,0,.85), 0 0 4px rgba(0,0,0,.8); }
#ar span.num { color: #E6C67E; text-shadow: 0 0 10px rgba(0,0,0,.8); }
#rule { margin-top: 30px; height: 14px; width: 420px; position: relative; }
#rule .line { position: absolute; top: 6px; height: 1px; width: 190px;
              background: linear-gradient(to right, rgba(230,198,126,0), rgba(230,198,126,.85)); }
#rule .l { left: 0; }
#rule .r { right: 0; transform: scaleX(-1); }
#rule .dia { position: absolute; left: 204px; top: 1px; width: 9px; height: 9px; transform: rotate(45deg);
             border: 1px solid rgba(230,198,126,.95); }
#en { font-family: "AmiriLatin"; color: #fff; font-size: 30px; line-height: 1.38; letter-spacing: .01em;
      max-width: 1400px; text-align: center; margin-top: 10px; text-wrap: balance;
      text-shadow: 0 0 10px rgba(0,0,0,.95), 0 0 3px rgba(0,0,0,.85); }
</style></head><body><div id="band"><div id="scrim"></div><div id="card">
<div id="ar"></div><div id="rule"><div class="line l"></div><div class="dia"></div><div class="line r"></div></div>
<div id="en"></div></div></div>
<script>
const AYAT = %(ayat)s;           // [{n, from, to, en, words: [[text, start, end]], num}]
const FIRST = AYAT[0].from, LAST = AYAT[AYAT.length - 1].to;
const clamp = x => Math.max(0, Math.min(1, x));
const ease = x => { x = clamp(x); return x * x * (3 - 2 * x); };
const q = (x, s) => Math.round(x / s) * s;
let shown = -1, spans = [];
function build(k) {
  const a = AYAT[k], ar = document.getElementById('ar');
  ar.innerHTML = '';
  spans = a.words.map(([w]) => { const s = document.createElement('span'); s.className = 'w'; s.textContent = w;
                                 ar.appendChild(s); ar.appendChild(document.createTextNode(' ')); return s; });
  const num = document.createElement('span'); num.className = 'num'; num.textContent = a.num; ar.appendChild(num);
  document.getElementById('en').textContent = a.en;
  shown = k;
}
window.seek = function (t) {
  const scrim = ease((t - FIRST + 0.4) / 1.6) * ease((LAST + 0.6 - t) / 1.6);
  document.getElementById('scrim').style.opacity = q(scrim, 0.02);
  const k = AYAT.findIndex(a => a.from <= t && t < a.to);
  const card = document.getElementById('card');
  if (k < 0) { card.style.opacity = 0; return 'none|' + q(scrim, 0.02).toFixed(2); }
  if (k !== shown) build(k);
  const a = AYAT[k];
  const appear = q(ease((t - a.from) / 0.6), 0.05), leave = q(ease((a.to - t) / 0.45), 0.05);
  const vis = Math.min(appear, leave);
  card.style.opacity = vis;
  card.style.transform = `translateY(${((1 - appear) * 12).toFixed(1)}px)`;
  card.style.filter = vis < 1 ? `blur(${((1 - vis) * 5).toFixed(2)}px)` : 'none';
  const rule = q(ease((t - a.from - 0.15) / 0.7), 0.05);
  document.querySelectorAll('#rule .line').forEach(l => l.style.width = (190 * rule) + 'px');
  document.querySelector('#rule .dia').style.opacity = rule;
  const en = q(ease((t - a.from - 0.3) / 0.6), 0.05);
  document.getElementById('en').style.opacity = 0.9 * en;
  const key = [k, appear, leave, rule, en];
  a.words.forEach(([w, s, e], i) => {
    const lit = q(ease((t - s + 0.05) / 0.3), 0.1);
    const glow = q(ease((t - s + 0.05) / 0.25) * ease((e + 0.25 - t) / 0.35), 0.1);
    spans[i].style.opacity = (0.38 + 0.62 * lit).toFixed(3);
    spans[i].style.textShadow = glow > 0
      ? `0 0 ${18}px rgba(255,226,170,${(0.55 * glow).toFixed(2)}), 0 0 14px rgba(0,0,0,.85), 0 0 4px rgba(0,0,0,.8)`
      : '';
    key.push(lit, glow);
  });
  return key.map(x => typeof x === 'number' ? x.toFixed(2) : x).join('|') + '|' + q(scrim, 0.02).toFixed(2);
};
</script></body></html>"""


def arabic_number(n: int) -> str:
    return "".join("٠١٢٣٤٥٦٧٨٩"[int(d)] for d in str(n))


def duration(path: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(path)], capture_output=True, text=True, check=True).stdout)


def layout(film_seconds: float) -> list:
    """Each ayah with the window it is on screen: from just before its first word
    until the next ayah begins to appear; the last until shortly after the voice stops."""
    items = json.loads(DATA.read_text(encoding="utf-8"))
    out = []
    for k, a in enumerate(items):
        start = max(0.3, a["start"] - LEAD)
        end = items[k + 1]["start"] - LEAD if k + 1 < len(items) else min(a["end"] + TAIL, film_seconds - 0.6)
        out.append({"n": a["n"], "from": round(start, 3), "to": round(end, 3), "en": a["en"],
                    # U+06DD with digits: Amiri Quran draws the ornamented end-of-ayah mark
                    "num": "\u06DD" + arabic_number(a["n"]), "words": a["words"]})
    return out


class Layer:
    """The text layer page, opened in Edge; ``shot(t)`` returns the PNG for time t."""

    def __init__(self, film_seconds: float) -> None:
        from playwright.sync_api import sync_playwright

        WORK.mkdir(parents=True, exist_ok=True)
        FRAMES.mkdir(parents=True, exist_ok=True)
        page = WORK / "layer.html"
        page.write_text(PAGE % {"quran": (FONTS / "AmiriQuran.ttf").as_uri(),
                                "latin": (FONTS / "Amiri-Regular.ttf").as_uri(), "w": W, "h": BAND_H,
                                "ayat": json.dumps(layout(film_seconds), ensure_ascii=False)}, encoding="utf-8")
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(channel="msedge", headless=True,
                                                 args=["--allow-file-access-from-files"])
        self.page = self._browser.new_page(viewport={"width": W, "height": BAND_H})
        self.page.goto(page.as_uri())
        self.page.evaluate("document.fonts.ready")
        self.cache: dict = {}

    def shot(self, t: float) -> Path:
        key = self.page.evaluate(f"seek({t})")
        if key not in self.cache:
            path = FRAMES / f"s{len(self.cache):05d}.png"
            self.page.screenshot(path=str(path), omit_background=True)
            self.cache[key] = path
        return self.cache[key]

    def close(self) -> None:
        self._browser.close()
        self._pw.stop()


def build_layer(seconds: float, film_seconds: float) -> Path:
    """Render the text layer for [0, seconds) as an ffconcat list of PNGs."""
    layer = Layer(film_seconds)
    runs: list = []                       # [path, frames]
    for f in range(int(round(seconds * FPS))):
        p = layer.shot(f / FPS)
        if runs and runs[-1][0] == p:
            runs[-1][1] += 1
        else:
            runs.append([p, 1])
        if f % (FPS * 30) == 0:
            print(f"  layer {f / FPS:6.1f} s, {len(layer.cache)} distinct frames", flush=True)
    layer.close()
    lst = WORK / "layer.ffconcat"
    lines = ["ffconcat version 1.0"]
    for p, n in runs:
        lines += [f"file '{p.as_posix()}'", f"duration {n / FPS:.6f}"]
    lines.append(f"file '{runs[-1][0].as_posix()}'")    # the demuxer needs the last file repeated
    lst.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"  {len(layer.cache)} distinct frames, {len(runs)} runs")
    return lst


def burn(preview: float = 0.0) -> Path:
    from yt_audio_filter.ffmpeg import check_nvenc_available

    total = duration(FILM)
    seconds = preview or total
    lst = build_layer(seconds, total)
    out = OUT / ("surah_nuh_leaf_ayat_preview.mp4" if preview else "surah_nuh_leaf_ayat.mp4")
    venc = (["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "19", "-b:v", "0"]
            if check_nvenc_available() else ["-c:v", "libx264", "-preset", "medium", "-crf", "18"])
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(FILM), "-f", "concat", "-safe", "0", "-i", str(lst),
           "-filter_complex", f"[1:v]fps={FPS},format=rgba[t];[0:v][t]overlay=0:{H - BAND_H}:eof_action=pass[v]",
           "-map", "[v]", "-map", "0:a", *venc, "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart"]
    if preview:
        cmd += ["-t", str(preview)]
    subprocess.run(cmd + [str(out)], check=True)
    print(out)
    return out


def stills(times: list) -> None:
    total = duration(FILM)
    layer = Layer(total)
    for t in times:
        png = layer.shot(t)
        dst = WORK / f"still_{t:g}.png"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", str(FILM), "-i", str(png),
                        "-filter_complex", f"[0:v][1:v]overlay=0:{H - BAND_H}", "-frames:v", "1", str(dst)],
                       check=True)
        print(dst)
    layer.close()


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "src"))
    sys.stdout.reconfigure(encoding="utf-8")
    what = sys.argv[1]
    if what == "stills":
        stills([float(x) for x in sys.argv[2].split(",")])
    elif what == "burn":
        burn(float(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[2] == "--preview" else 0.0)
