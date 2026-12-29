"""The number train: 1 to 20, each number said once in the whole film.

    python -m counting.train nl --timeline
    python -m counting.train nl --stills 4,12           # PNG frames, to check a look
    python -m counting.train nl --count 5               # a short film with five wagons, as a preview
    python -m counting.train nl                         # -> output/numbers/train_nl.mp4

Every number paints one more wagon behind the locomotive (``engine/train.js``). A count never
starts again (owner, 2026-12-25). The voice is the plain ElevenLabs recording
(``elifba/audio/numbers_tts``), without the child shift that made it sound like a robot.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from counting.render import FPS, OUT, H, W, encode

ROOT = Path(__file__).resolve().parent
VOICE = ROOT.parent / "elifba" / "audio" / "numbers_tts"
TITLES = {"nl": "De Cijfertrein", "en": "The Number Train", "tr": "Sayı Treni", "ar": "قطار الأرقام"}
__all__ = ["FPS", "TITLES", "clip", "open_page"]


def clip(lang: str, n: int) -> Path:
    """The recording as ElevenLabs made it. Arabic has none before 2027-01-12: a free voice, unfiltered, stands in
    (``python -m counting.voice_ar --plain``)."""
    stand_in = VOICE.parent / "numbers_edge" / f"{lang}_plain" / f"{n}.wav"
    return next((f for f in (VOICE / lang / f"{n}.wav", VOICE / lang / f"{n}.mp3", stand_in) if f.exists()), VOICE / lang / f"{n}.wav")


def open_page(lang: str, count: int = 20):
    import soundfile as sf
    from playwright.sync_api import sync_playwright
    durs = [round(sf.info(str(clip(lang, n))).duration, 3) if clip(lang, n).exists() else 0.9 for n in range(1, count + 1)]
    pw = sync_playwright().start()
    browser = pw.chromium.launch(channel="msedge", headless=True, args=["--allow-file-access-from-files", "--ignore-gpu-blocklist", "--use-angle=d3d11"])
    page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
    errors: list = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.add_init_script(f"window.__CFG = {json.dumps({'lang': lang, 'durs': durs, 'title': TITLES[lang], 'count': count}, ensure_ascii=False)};")
    page.goto((ROOT / "engine" / "train.html").as_uri())
    page.evaluate("Promise.all([document.fonts.load('900 250px Nunito', 'Dş'), document.fonts.load('700 330px Scheherazade', 'قط')])")
    if not page.evaluate("!!window.seek"):
        raise SystemExit("the engine did not start: " + " | ".join(errors[:4]))
    return pw, browser, page, errors


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("lang", choices=sorted(TITLES))
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--stills", help="comma-separated seconds")
    ap.add_argument("--range", help="START,END in seconds")
    ap.add_argument("--timeline", action="store_true")
    ap.add_argument("--out", help="folder for the stills")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    pw, browser, page, errors = open_page(args.lang, args.count)
    try:
        info = page.evaluate("window.__film")
        print(f"{args.lang}: {info['duration']:.1f} s, off it goes at {info['depart']:.1f}")
        if args.timeline:
            print("  " + "  ".join(f"{c['n']}:{c['said']:.1f}" for c in info["cells"]))
        elif args.stills:
            d = Path(args.out) if args.out else OUT / "stills_train"
            d.mkdir(parents=True, exist_ok=True)
            for t in (float(x) for x in args.stills.split(",")):
                t0 = time.time()
                k = page.evaluate(f"seek({t})")
                f = d / f"{args.lang}_{t:07.2f}.png"
                page.screenshot(path=str(f))
                print(f"{f}  ({k} moments, {time.time() - t0:.1f} s)", flush=True)
        else:
            a, b = (float(x) for x in args.range.split(",")) if args.range else (0.0, info["duration"])
            out = OUT / (f"train_{args.lang}" + (f"_{args.count}" if args.count != 20 else "") + (f"_{a:g}-{b:g}s" if args.range else "") + ".mp4")
            encode(page, info, {n: clip(args.lang, n) for n in range(1, args.count + 1)}, out, a, min(b, info["duration"]))
            print("Rendered:", out)
        for e in dict.fromkeys(errors):
            print("browser:", e[:1500])
    finally:
        browser.close()
        pw.stop()


if __name__ == "__main__":
    main()
