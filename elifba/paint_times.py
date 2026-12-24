"""Measure how long the brush takes to paint each letter in the paper style, at its
slow, measured pace, and save it to ``elifba/data/paint_times.json``.

    python -m elifba.paint_times karisik_hareke

The storyboard gives every letter exactly this time (``storyboard.paint_seconds``),
so rerun this whenever the brush's speed, the letters' size or the props change.
The time runs from the brush leaving its rest to its return, dips and rinses included,
with the time to its last stroke beside it.
"""

from __future__ import annotations

import json
import sys

from elifba import storyboard
from elifba.render import TTS_LESSONS, open_page
from elifba.storyboard import PAINT_TIMES_FILE, episode


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    lesson = sys.argv[1] if len(sys.argv) > 1 else "karisik_hareke"
    if lesson in TTS_LESSONS:                      # the lesson as it is rendered (ders 5's words)
        storyboard.ARABIC_VOICE = "tts"
    tl = episode(lesson, style="paper", fit=False)
    pw, browser, page = open_page(tl)
    try:
        times = page.evaluate("window.__brushTimes()")
    finally:
        browser.close()
        pw.stop()
    known = json.loads(PAINT_TIMES_FILE.read_text(encoding="utf-8")) if PAINT_TIMES_FILE.exists() else {}
    for t in times:
        if t["type"] == "letter":
            # the whole performance, and the part up to the last stroke (the first hearing
            # may start then: the brush goes home while the letter is said)
            known[t["text"]] = {"total": round(t["natural"], 2), "last": round(t["lastNatural"], 2)}
        elif t["type"] == "triple":                # three forms: when each one's hareke is done
            known[t["text"]] = {"total": round(t["natural"], 2), "last": round(t["lastNatural"], 2), "ends": t["ends"]}
        elif t["type"] == "words":                 # ders 2: the letter alone, then in each word
            known[t["text"]] = {"total": round(t["natural"], 2), "groups": t["groups"]}
    PAINT_TIMES_FILE.write_text(json.dumps(known, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"{sum(t['type'] in ('letter', 'triple', 'words') for t in times)} sheets -> {PAINT_TIMES_FILE}")


if __name__ == "__main__":
    main()
