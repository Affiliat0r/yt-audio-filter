"""Burn the Arabic of each ayah, with its English translation beneath, into the
finished Surah Nuh film (the owner's request before the upload, 2026-11-29).

    python -m nuh.ayat cards                 # one transparent PNG per ayah -> output/nuh/ayat/cards/
    python -m nuh.ayat stills 30,80,200      # full frames with the text, to check the look
    python -m nuh.ayat burn [--preview 40]   # -> output/nuh/surah_nuh_leaf_ayat.mp4 (or a preview)

The text is Tanzil's Uthmani script and Sahih International (api.alquran.cloud),
set in Amiri Quran, a Naskh face made for the mushaf, white over the dark trees
at the bottom of the frame. The timings in ``data/ayat_taleb.json`` come from
faster-whisper (medium, Arabic) word timestamps aligned to the Uthmani text:
224 of 226 words matched, every ayah's first word among them. Each ayah shows
from just before its first word to just before the next ayah's first word.
Ahmed Taleb starts at ayah 1 with no basmala, so none is shown.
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
CARDS = OUT / "ayat" / "cards"

W, H = 1920, 1080
CARD_H = 470            # cards cover the bottom of the frame, where the trees are dark
LEAD = 0.3              # the text appears this long before the ayah is heard
FADE = 0.35
TAIL = 1.5              # the last ayah stays this long after the recitation ends

FONTS = Path("C:/Windows/Fonts")

PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: "AmiriQuran"; src: url("%(quran)s"); }
@font-face { font-family: "AmiriLatin"; src: url("%(latin)s"); }
html, body { margin: 0; background: transparent; }
#card { width: %(w)dpx; height: %(h)dpx; display: flex; flex-direction: column;
        justify-content: flex-end; align-items: center; box-sizing: border-box; padding-bottom: 58px; }
.ar { font-family: "AmiriQuran"; direction: rtl; color: #fff; font-size: 56px; line-height: 1.85;
      max-width: 1600px; text-align: center;
      text-shadow: 0 0 14px rgba(0,0,0,.9), 0 0 4px rgba(0,0,0,.8); }
.en { font-family: "AmiriLatin"; color: rgba(255,255,255,.9); font-size: 30px; line-height: 1.35;
      max-width: 1400px; text-align: center; margin-top: 52px;
      text-shadow: 0 0 10px rgba(0,0,0,.95), 0 0 3px rgba(0,0,0,.85); }
</style></head><body><div id="card"><div class="ar" id="ar"></div><div class="en" id="en"></div></div></body></html>"""


def arabic_number(n: int) -> str:
    return "".join("٠١٢٣٤٥٦٧٨٩"[int(d)] for d in str(n))


def ayat() -> list:
    return json.loads(DATA.read_text(encoding="utf-8"))


def windows(items: list, film_seconds: float) -> list:
    """(start, end) on screen for each ayah: from just before it is heard until
    just before the next one is, the last until shortly after the voice stops."""
    out = []
    for k, a in enumerate(items):
        start = max(0.5, a["start"] - LEAD)
        end = items[k + 1]["start"] - LEAD if k + 1 < len(items) else min(a["end"] + TAIL, film_seconds - 0.5)
        out.append((round(start, 3), round(end, 3)))
    return out


def cards() -> None:
    from playwright.sync_api import sync_playwright

    CARDS.mkdir(parents=True, exist_ok=True)
    page_html = OUT / "ayat" / "card.html"
    page_html.write_text(PAGE % {"quran": (FONTS / "AmiriQuran.ttf").as_uri(),
                                 "latin": (FONTS / "Amiri-Regular.ttf").as_uri(), "w": W, "h": CARD_H},
                         encoding="utf-8")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True, args=["--allow-file-access-from-files"])
        page = browser.new_page(viewport={"width": W, "height": CARD_H})
        page.goto(page_html.as_uri())
        page.evaluate("document.fonts.ready")
        for a in ayat():
            # U+06DD followed by digits: Amiri Quran draws the ornamented end-of-ayah mark
            page.evaluate("([ar, en]) => { document.getElementById('ar').textContent = ar;"
                          " document.getElementById('en').textContent = en; }",
                          [a["ar"] + " \u06DD" + arabic_number(a["n"]), a["en"]])
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(CARDS / f"ayah_{a['n']:02d}.png"), omit_background=True)
        browser.close()
    print(f"{len(ayat())} cards -> {CARDS}")


def duration(path: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(path)], capture_output=True, text=True, check=True).stdout)


def filter_graph(wins: list, first_input: int = 1) -> str:
    parts, last = [], "0:v"
    for k, (s, e) in enumerate(wins):
        d = e - s
        i = first_input + k
        parts.append(f"[{i}:v]format=rgba,fade=t=in:st=0:d={FADE}:alpha=1,"
                     f"fade=t=out:st={d - FADE:.3f}:d={FADE}:alpha=1,setpts=PTS-STARTPTS+{s}/TB[c{k}]")
        nxt = f"v{k}"
        parts.append(f"[{last}][c{k}]overlay=0:{H - CARD_H}:eof_action=pass:enable='between(t,{s},{e})'[{nxt}]")
        last = nxt
    return ";".join(parts), last


def burn(preview: float = 0.0, out: Path = None) -> Path:
    from yt_audio_filter.ffmpeg import check_nvenc_available

    total = duration(FILM)
    wins = windows(ayat(), total)
    keep = [(k, w) for k, w in enumerate(wins) if not preview or w[0] < preview]
    if preview:
        keep = [(k, (s, min(e, preview))) for k, (s, e) in keep]
    out = out or OUT / ("surah_nuh_leaf_ayat_preview.mp4" if preview else "surah_nuh_leaf_ayat.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error", "-stats", "-i", str(FILM)]
    for k, (s, e) in keep:
        cmd += ["-loop", "1", "-framerate", "24", "-t", f"{e - s:.3f}", "-i", str(CARDS / f"ayah_{k + 1:02d}.png")]
    graph, last = filter_graph([w for _, w in keep])
    venc = (["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "19", "-b:v", "0"]
            if check_nvenc_available() else ["-c:v", "libx264", "-preset", "medium", "-crf", "18"])
    cmd += ["-filter_complex", graph, "-map", f"[{last}]", "-map", "0:a", *venc, "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart"]
    if preview:
        cmd += ["-t", str(preview)]
    cmd.append(str(out))
    subprocess.run(cmd, check=True)
    print(out)
    return out


def stills(times: list) -> None:
    total = duration(FILM)
    wins = windows(ayat(), total)
    for t in times:
        k = next((k for k, (s, e) in enumerate(wins) if s <= t < e), None)
        dst = OUT / "ayat" / f"still_{t:g}.png"
        cmd = ["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", str(FILM)]
        if k is None:
            cmd += ["-frames:v", "1", str(dst)]
        else:
            cmd += ["-i", str(CARDS / f"ayah_{k + 1:02d}.png"), "-filter_complex",
                    f"[0:v][1:v]overlay=0:{H - CARD_H}", "-frames:v", "1", str(dst)]
        subprocess.run(cmd, check=True)
        print(dst, "ayah", None if k is None else k + 1)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "src"))
    sys.stdout.reconfigure(encoding="utf-8")
    what = sys.argv[1]
    if what == "cards":
        cards()
    elif what == "stills":
        stills([float(x) for x in sys.argv[2].split(",")])
    elif what == "burn":
        burn(float(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[2] == "--preview" else 0.0)
