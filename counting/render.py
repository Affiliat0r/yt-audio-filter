"""Render a counting video: one big watercolour painting that grows, 1 to 20.

    python -m counting.render nl                      # -> output/numbers/numbers_nl.mp4
    python -m counting.render nl --stills 1,8.5,40    # a few PNG frames, to check a look
    python -m counting.render nl --range 0,40         # a slice, as a preview (same frames, same voice)
    python -m counting.render en --timeline           # length, chapters, what is said when

The picture is drawn by ``engine/`` in the browser (three.js on the GPU), every frame a pure
function of time. The timeline is made there too, from the lengths of the spoken numbers
(voice B, ``elifba/audio/dub_b/audio/numbers_tts``), so every language stays in step with
its own voice. Arabic is laid out from right to left, with Arabic digits. Not part of Elif-Ba (owner, 2026-12-24).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "output" / "numbers"
VOICE = ROOT.parent / "elifba" / "audio" / "dub_b" / "audio" / "numbers_tts"
W, H, FPS = 1920, 1080, 30
TITLES = {"nl": "Tellen tot 20", "en": "Count to 20", "tr": "20'ye Kadar Sayalım", "ar": "العد إلى ٢٠"}
#: Arabic has no voice B yet (``counting/voice_ar.py`` says why): a free voice stands in
VOICE_AR = ROOT.parent / "elifba" / "audio" / "numbers_edge" / "ar"


def clip(lang: str, n: int) -> Path:
    return (VOICE_AR if lang == "ar" else VOICE / lang) / f"{n}.wav"


def voice(lang: str) -> list:
    import soundfile as sf
    return [round(sf.info(str(clip(lang, n))).duration, 3) for n in range(1, 21)]


def open_page(lang: str):
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    browser = pw.chromium.launch(channel="msedge", headless=True, args=["--allow-file-access-from-files", "--ignore-gpu-blocklist", "--use-angle=d3d11"])
    page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
    errors: list = []
    page.on("console", lambda m: errors.append(m.text) if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    cfg = {"lang": lang, "durs": voice(lang), "title": TITLES[lang]}
    page.add_init_script(f"window.__CFG = {json.dumps(cfg, ensure_ascii=False)};")
    page.goto((ROOT / "engine" / "index.html").as_uri())
    page.evaluate("Promise.all([document.fonts.load('900 250px Nunito', 'Aş0'), document.fonts.load('700 330px Scheherazade', 'العد٢')])")
    if not page.evaluate("!!window.seek"):
        raise SystemExit("the engine did not start: " + " | ".join(errors[:4]))
    return pw, browser, page, errors


def mix(film: dict, sounds: dict, wav: Path) -> None:
    """Every spoken word at its time, each as loud as the others, nothing else."""
    import numpy as np
    import soundfile as sf
    rate = 48000
    bus = np.zeros(int((film["duration"] + 0.5) * rate), dtype=np.float32)
    clips = {}
    for n, src in sounds.items():
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-f", "f32le", "-ac", "1", "-ar", str(rate), "-"],
                             capture_output=True, check=True).stdout
        x = np.frombuffer(raw, dtype=np.float32).copy()
        loud = np.abs(x) > 0.02 * np.abs(x).max()
        x *= 10 ** (-20 / 20) / np.sqrt(np.mean(x[loud] ** 2))
        f = int(0.008 * rate)
        x[:f] *= np.linspace(0, 1, f)
        x[-f:] *= np.linspace(1, 0, f)
        clips[n] = x
    for a in film["audio"]:
        i, x = int(a["t"] * rate), clips[a["n"]]
        bus[i:i + len(x)] += x[: max(0, len(bus) - i)]
    peak = float(np.abs(bus).max())
    sf.write(str(wav), bus * min(1.0, 0.9 / peak), rate, subtype="PCM_16")


def encode(page, info: dict, sounds: dict, out: Path, start: float, end: float) -> None:
    """The frames from ``start`` to ``end`` and the words in them (``sounds``: what ``n`` in info["audio"] sounds like)."""
    wav = out.with_suffix(".wav")
    mix(info, sounds, wav)
    first, frames = int(round(start * FPS)), int(round((end - start) * FPS))
    partial = out.with_name(out.stem + ".partial.mp4")
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
         "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", str(wav), "-map", "0:v", "-map", "1:a",
         "-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq", "-rc", "vbr", "-cq", "17", "-b:v", "0", "-pix_fmt", "yuv420p", "-profile:v", "high",
         "-af", "loudnorm=I=-17:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(partial)],
        stdin=subprocess.PIPE)
    t0 = time.time()
    try:
        for i in range(frames):
            page.evaluate(f"seek({(first + i) / FPS})")
            enc.stdin.write(page.screenshot(type="jpeg", quality=97))
            if i % (FPS * 10) == 0:
                print(f"  frame {i}/{frames}  {time.time() - t0:.0f}s", flush=True)
    finally:
        enc.stdin.close()
    if enc.wait() != 0:
        raise SystemExit("ffmpeg failed")
    partial.replace(out)
    wav.unlink(missing_ok=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("lang", choices=sorted(TITLES))
    ap.add_argument("--stills", help="comma-separated seconds")
    ap.add_argument("--range", help="START,END in seconds")
    ap.add_argument("--timeline", action="store_true")
    ap.add_argument("--out", help="folder for the stills")
    ap.add_argument("--thumbnail", action="store_true", help="the title and the middle of the finished painting, 1280x720")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    pw, browser, page, errors = open_page(args.lang)
    try:
        info = page.evaluate("window.__film")
        print(f"{args.lang}: {info['duration']:.1f} s")
        if args.timeline:
            for c in info["cells"]:
                print(f"  {c['n']:>2}  leaves {c['leave']:7.2f}  there {c['arrive']:7.2f}  done {c['end']:7.2f}  ({c['end'] - c['leave']:.1f} s)")
            print(f"  recap from {info['recap']:.2f}")
        elif args.thumbnail:
            from PIL import Image
            import io
            page.evaluate("window.__VIEW = { x: __probe.sheet.PW / 2, y: 1640, z: 0.337 }")
            page.evaluate(f"seek({info['recap'] + 2.6})")
            out = OUT / f"numbers_{args.lang}_thumb.jpg"
            Image.open(io.BytesIO(page.screenshot(type="png"))).convert("RGB").resize((1280, 720), Image.LANCZOS).save(out, quality=93)
            print(out)
        elif args.stills:
            d = Path(args.out) if args.out else OUT / "stills"
            d.mkdir(parents=True, exist_ok=True)
            for t in (float(x) for x in args.stills.split(",")):
                t0 = time.time()
                n = page.evaluate(f"seek({t})")
                p = d / f"{args.lang}_{t:07.2f}.png"
                page.screenshot(path=str(p))
                print(f"{p}  ({n} moments, {time.time() - t0:.1f} s)", flush=True)
        else:
            a, b = (float(x) for x in args.range.split(",")) if args.range else (0.0, info["duration"])
            out = OUT / (f"numbers_{args.lang}" + (f"_preview_{a:g}-{b:g}s" if args.range else "") + ".mp4")
            encode(page, info, {n: clip(args.lang, n) for n in range(1, 21)}, out, a, min(b, info["duration"]))
            print("Rendered:", out)
        for e in dict.fromkeys(errors):
            print("browser:", e[:400])
    finally:
        browser.close()
        pw.stop()


if __name__ == "__main__":
    main()
