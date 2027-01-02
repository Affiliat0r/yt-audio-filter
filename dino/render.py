"""The little dinosaurs: a story drawn and sounded in code, nothing from outside.

    python -m dino.render --stills 2,10,20     # PNG frames
    python -m dino.render --range 0,10         # a slice
    python -m dino.render                      # -> output/dino/dino_preview.mp4

The picture is one shader (``engine/world.js``) over the animals' points (``engine/dinos.js``);
``engine/film.js`` is the story. Every frame is a pure function of time. The sound (river, wind,
birds, steps, the animals' calls) is computed in ``sound.py``; there is no music and no speech.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "output" / "dino"
W, H, FPS = 1920, 1080, 30


def open_page():
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    browser = pw.chromium.launch(channel="msedge", headless=True, args=["--allow-file-access-from-files", "--ignore-gpu-blocklist", "--use-angle=d3d11"])
    page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
    page.set_default_timeout(300000)
    errors: list = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto((ROOT / "engine" / "index.html").as_uri(), timeout=300000)
    if not page.evaluate("!!window.seek"):
        raise SystemExit("the engine did not start: " + " | ".join(errors[:4])[:3000])
    return pw, browser, page, errors


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--stills")
    ap.add_argument("--range")
    ap.add_argument("--moments", type=int, default=6, help="samples a frame (edges and motion blur)")
    args = ap.parse_args()
    (OUT / "stills").mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    pw, browser, page, errors = open_page()
    try:
        film = page.evaluate("window.__film")
        print(f"{film['duration']:.1f} s, {len(film['steps'])} steps, engine up in {time.time() - t0:.0f} s", flush=True)
        if args.stills:
            for t in (float(x) for x in args.stills.split(",")):
                t1 = time.time()
                page.evaluate(f"seek({t}, {args.moments})")
                f = OUT / "stills" / f"{t:06.2f}.png"
                page.screenshot(path=str(f))
                print(f, f"{time.time() - t1:.1f} s", flush=True)
        else:
            from dino.sound import build
            a, b = (float(x) for x in args.range.split(",")) if args.range else (0.0, film["duration"])
            out = OUT / ("dino_preview" + (f"_{a:g}-{b:g}" if args.range else "") + ".mp4")
            wav = out.with_suffix(".wav")
            build(film, wav)
            part = out.with_name(out.stem + ".partial.mp4")
            enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-", "-ss", str(a), "-t", str(b - a), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                                    "-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq", "-rc", "vbr", "-cq", "18", "-b:v", "0", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(part)], stdin=subprocess.PIPE)
            n = round((b - a) * FPS)
            for i in range(n):
                page.evaluate(f"seek({a + i / FPS}, {args.moments})")
                enc.stdin.write(page.screenshot(type="jpeg", quality=97))
                if i % 90 == 0:
                    print(f"  frame {i}/{n}  {time.time() - t0:.0f} s", flush=True)
            enc.stdin.close()
            if enc.wait():
                raise SystemExit("ffmpeg failed")
            part.replace(out)
            print("Rendered:", out)
        for e in dict.fromkeys(errors):
            print("browser:", e[:1500])
    finally:
        browser.close()
        pw.stop()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
