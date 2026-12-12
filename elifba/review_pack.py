"""Build a review pack for the elifba-critic agent (.claude/agents/elifba-critic.md).

    python -m elifba.review_pack --iter N [--lesson karisik_hareke]

Writes output/elifba/review/iterNN/: notes, a time sheet, every key moment of
three letters (sheet arriving, painting, dips, finished, said), motion strips,
1:1 close-ups, the besmele, title and ending, and an audio report (what Whisper
hears in each voice-B clip and in Diyanet's original). Paper style, voice B.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from elifba.dub import dub_timeline
from elifba.render import OUT_DIR, open_page
from elifba.storyboard import ROOT, episode

NOTES = """# Elif-Ba lesson under review

**Lesson:** {subtitle} (ders {number}), {duration:.0f} s, {n} items: {items}.
Each item is one Arabic letter with one hareke (fetha red-orange above, kesra blue
below, damme green above), in a shuffled order. The format of this lesson (a
quiz): the letter appears and is painted; a silence follows so the child can say
it first; then the voice says it once, with a pause to repeat.

**Audience:** three-year-olds. YouTube, watched on phones and TVs.

**Owner's standing rules:** no faces, figures, characters or creatures; no music;
nothing on or near a letter that a child could read as part of it (a bar beside
alif read as a second alif, a pen under a letter as a kasra, a dark nib beside a
dot as a dot); every glyph as rendered must be correct; calm; five minutes at most.

**Owner's declared choices (do not score down):**
- The paper style: an artist's desk seen from above, a brush painting each
  letter in watercolour; the brush is visible while it paints (the owner asked
  for a creative, real paint job).
- Voice B: the letters (and the besmele) are said by a little girl's voice,
  made from Diyanet's own recordings (re-voiced), not text-to-speech.
- The opening besmele and the "Elif-Ba" title, and "Aferin!" at the end.
"""


def label(img: Image.Image, text: str) -> Image.Image:
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 12 + 9 * len(text), 26], fill=(0, 0, 0))
    d.text((6, 6), text, fill=(255, 255, 0))
    return img


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--iter", type=int, required=True)
    ap.add_argument("--lesson", default="karisik_hareke")
    args = ap.parse_args()
    out = OUT_DIR / "review" / f"iter{args.iter:02d}"
    out.mkdir(parents=True, exist_ok=True)

    tl = episode(args.lesson, style="paper")
    original = json.loads(json.dumps(tl["audio"]))
    dub_timeline(tl)
    letters = [s for s in tl["scenes"] if s["type"] == "letter"]
    (out / "notes.md").write_text(NOTES.format(subtitle=tl["subtitle"], number=tl["number"], duration=tl["duration"],
                                               n=len(letters), items=" ".join(tl["items"])), encoding="utf-8")

    shots = []                                     # (name, t)
    besmele = next(s for s in tl["scenes"] if s["type"] == "besmele")
    title = next(s for s in tl["scenes"] if s["type"] == "title")
    outro = next(s for s in tl["scenes"] if s["type"] == "outro")
    shots += [(f"besmele_{t:.1f}", t) for t in (besmele["start"] + 1.0, besmele["start"] + 4.0, besmele["end"] - 0.3)]
    shots += [(f"title_{t:.1f}", t) for t in (title["start"] + 0.8, title["start"] + 2.0, title["end"] - 0.2)]
    shots += [(f"outro_{t:.1f}", t) for t in (outro["start"] + 1.0, outro["start"] + 3.0, outro["end"] - 0.6)]
    picks = [letters[0], letters[1], letters[len(letters) // 2]]
    for k, s in enumerate(picks):
        said = next((a["t"] for a in tl["audio"] if s["start"] <= a["t"] < s["end"]), s["end"])
        for f in (0.2, 0.5, 0.8, 1.1, 1.4, 1.7, 2.0, 2.3, 2.6, 2.9, 3.2):
            t = s["start"] + f
            shots.append((f"paint_{k}_{f:.2f}s", t))
        shots.append((f"paint_{k}_silence", s["start"] + 4.6))
        shots.append((f"paint_{k}_said", said + 0.3))
        shots.append((f"paint_{k}_end", s["end"] - 0.2))
        for j in range(12):
            shots.append((f"strip_{k}_{j:02d}", s["start"] + 0.9 + j * 0.1))
    sheet_ts = [i * tl["duration"] / 24 for i in range(24)]
    shots += [(f"sheet_{i:02d}", t) for i, t in enumerate(sheet_ts)]

    pw, browser, page = open_page(tl)
    imgs = {}
    times = page.evaluate("window.__brushTimes()")
    try:
        for name, t in shots:
            page.evaluate(f"seek({t})")
            p = out / f"_{name}.png"
            page.screenshot(path=str(p))
            imgs[name] = (Image.open(p).convert("RGB"), t)
    finally:
        browser.close()
        pw.stop()

    for name, (im, t) in imgs.items():
        if name.startswith(("besmele", "title", "outro", "paint")):
            k = name.split("_")[1] if name.startswith("paint") else None
            text = f"  [{picks[int(k)]['text']}]" if k is not None and k.isdigit() else ""
            label(im.copy(), f"{name}{text}  t={t:.2f}s").save(out / f"{name}.jpg", quality=90)
    for k, s in enumerate(picks):
        im, _ = imgs[f"paint_{k}_end"]
        im.crop((460, 120, 1460, 980)).save(out / f"close_{k}.jpg", quality=95)
        frames = [imgs[f"strip_{k}_{j:02d}"] for j in range(12)]
        strip = Image.new("RGB", (480 * 4, 270 * 3))
        for j, (fim, t) in enumerate(frames):
            strip.paste(label(fim.resize((480, 270)), f"t={t:.2f}"), ((j % 4) * 480, (j // 4) * 270))
        strip.save(out / f"strip_{k}.jpg", quality=90)
    sheet = Image.new("RGB", (480 * 6, 270 * 4))
    for i in range(24):
        fim, t = imgs[f"sheet_{i:02d}"]
        sheet.paste(label(fim.resize((480, 270)), f"t={t:.1f}"), ((i % 6) * 480, (i // 6) * 270))
    sheet.save(out / "time_sheet.jpg", quality=90)
    for p in out.glob("_*.png"):
        p.unlink()

    # the audio report: Whisper on each clip, voice B and the original
    from faster_whisper import WhisperModel

    model = WhisperModel("medium", device="cpu", compute_type="int8")

    def hear(path: Path) -> str:
        segs, _ = model.transcribe(str(path), language="ar", beam_size=5)
        return " ".join(s.text.strip() for s in segs)

    rows = ["# Audio report (voice B)", "",
            "Measured from the engine's own brush timeline: `painted` is when the last stroke ends, `rest` when the brush is back.", "",
            "| t (s) | scene | should say | voice B: Whisper hears | Diyanet original: Whisper hears | clip s | voice after last stroke (s) | brush at rest before voice (s) |",
            "|---|---|---|---|---|---|---|---|"]
    for a, o in zip(tl["audio"], original):
        sc = next((s for s in tl["scenes"] if s["start"] <= a["t"] < s.get("end", 1e9) and s["type"] in ("letter", "besmele")), None)
        text = sc.get("text", "بسم الله الرحمن الرحيم") if sc else "?"
        bt = next((b for b in times if sc and abs(b["start"] - sc["start"]) < 1e-3), None)
        gap = f"{a['t'] - bt['lastStroke']:.2f}" if bt and bt["lastStroke"] and sc["type"] == "letter" else "-"
        rest = f"{a['t'] - bt['rest']:.2f}" if bt and sc["type"] == "letter" else "-"
        rows.append(f"| {a['t']:.2f} | {sc['type'] if sc else '-'} | {text} | {hear(ROOT / a['path'])} | {hear(ROOT / o['path'])} | "
                    f"{a['dur']:.2f} | {gap} | {rest} |" if sc else "")
    rows += ["", "The besmele is painted while it is recited (it is not a quiz)."]
    (out / "audio.md").write_text("\n".join(rows), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
