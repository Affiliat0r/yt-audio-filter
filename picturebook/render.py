"""Render the picture book: twenty first words, painted and written by the brush.

    python -m picturebook.render nl --timeline
    python -m picturebook.render nl --stills 5,12,16    # PNG frames, to check a look
    python -m picturebook.render ar --range 0,30        # a slice, as a preview
    python -m picturebook.render nl                     # -> output/picturebook/picturebook_nl.mp4
    python -m picturebook.render nl --only house,cat    # just these pages

The picture is drawn by ``engine/`` in the browser, every frame a pure function of time, with
the paint, the brush and the hand of the counting films. The brief is in
docs/lessons-learned.md, Part II, "Picture book".
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from counting.render import FPS, H, W, encode

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "output" / "picturebook"
VOICE = ROOT.parent / "elifba" / "audio" / "picturebook"
LANGS = ("nl", "en", "tr", "ar")
TITLES = {"nl": ["Mijn", "eerste", "woorden"], "en": ["My", "First", "Words"], "tr": ["İlk", "Kelimelerim"], "ar": ["كلماتي", "الأولى"]}
#: picture, Dutch, English, Turkish, Arabic (owner's OK on the twenty words: 2026-12-25)
WORDS = [
    ("house", "huis", "house", "ev", "بَيْت"),
    ("door", "deur", "door", "kapı", "بَاب"),
    ("chair", "stoel", "chair", "sandalye", "كُرْسِيّ"),
    ("book", "boek", "book", "kitap", "كِتَاب"),
    ("ball", "bal", "ball", "top", "كُرَة"),
    ("car", "auto", "car", "araba", "سَيَّارَة"),
    ("apple", "appel", "apple", "elma", "تُفَّاحَة"),
    ("bread", "brood", "bread", "ekmek", "خُبْز"),
    ("milk", "melk", "milk", "süt", "حَلِيب"),
    ("egg", "ei", "egg", "yumurta", "بَيْضَة"),
    ("date", "dadel", "date", "hurma", "تَمْرَة"),
    ("cat", "kat", "cat", "kedi", "قِطَّة"),
    ("bird", "vogel", "bird", "kuş", "عُصْفُور"),
    ("fish", "vis", "fish", "balık", "سَمَكَة"),
    ("sheep", "schaap", "sheep", "koyun", "خَرُوف"),
    ("butterfly", "vlinder", "butterfly", "kelebek", "فَرَاشَة"),
    ("mosque", "moskee", "mosque", "cami", "مَسْجِد"),
    ("lantern", "lantaarn", "lantern", "fener", "فَانُوس"),
    ("palm", "palmboom", "palm tree", "palmiye", "نَخْلَة"),
    ("moon", "maan", "moon", "ay", "قَمَر"),
]

#: the second book (owner, 2027-01-02: "4x word vids for the different langs"): twenty new words
TITLES2 = {"nl": ["Nog meer", "eerste", "woorden"], "en": ["More", "First", "Words"], "tr": ["Yeni", "Kelimelerim"], "ar": ["كلمات", "جديدة"]}
WORDS2 = [
    ("sun", "zon", "sun", "güneş", "شَمْس"),
    ("cloud", "wolk", "cloud", "bulut", "سَحَابَة"),
    ("star", "ster", "star", "yıldız", "نَجْمَة"),
    ("tree", "boom", "tree", "ağaç", "شَجَرَة"),
    ("flower", "bloem", "flower", "çiçek", "زَهْرَة"),
    ("banana", "banaan", "banana", "muz", "مَوْز"),
    ("carrot", "wortel", "carrot", "havuç", "جَزَر"),
    ("grapes", "druiven", "grapes", "üzüm", "عِنَب"),
    ("lemon", "citroen", "lemon", "limon", "لَيْمُون"),
    ("train", "trein", "train", "tren", "قِطَار"),
    ("boat", "boot", "boat", "tekne", "قَارِب"),
    ("plane", "vliegtuig", "plane", "uçak", "طَائِرَة"),
    ("bicycle", "fiets", "bike", "bisiklet", "دَرَّاجَة"),
    ("key", "sleutel", "key", "anahtar", "مِفْتَاح"),
    ("cup", "beker", "cup", "bardak", "كُوب"),
    ("shoe", "schoen", "shoe", "ayakkabı", "حِذَاء"),
    ("bed", "bed", "bed", "yatak", "سَرِير"),
    ("duck", "eend", "duck", "ördek", "بَطَّة"),
    ("elephant", "olifant", "elephant", "fil", "فِيل"),
    ("turtle", "schildpad", "turtle", "kaplumbağa", "سُلَحْفَاة"),
]


def clip(lang: str, pic: str) -> Path:
    return VOICE / lang / f"{pic}.wav"


def seconds(lang: str, pic: str) -> float:
    import soundfile as sf
    f = clip(lang, pic)
    return round(sf.info(str(f)).duration, 3) if f.exists() else 0.8


def open_page(lang: str, only: list | None = None, book: int = 1):
    from playwright.sync_api import sync_playwright
    rows = [w for w in (WORDS2 if book == 2 else WORDS) if not only or w[0] in only]
    pages = [{"pic": w[0], "word": w[1 + LANGS.index(lang)], "dur": seconds(lang, w[0])} for w in rows]
    cfg = {"lang": lang, "pages": pages, "title": (TITLES2 if book == 2 else TITLES)[lang], "cover": "flower" if book == 2 else "butterfly", "speed": 1090 if book == 2 else 980, "gap": 0.38 if book == 2 else 0.7}   # book 2: inside six minutes
    if lang == "ar":
        cfg["arabic"] = json.loads((ROOT / "data" / "arabic.json").read_text(encoding="utf-8"))
    pw = sync_playwright().start()
    browser = pw.chromium.launch(channel="msedge", headless=True, args=["--allow-file-access-from-files", "--ignore-gpu-blocklist", "--use-angle=d3d11"])
    page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
    errors: list = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.add_init_script(f"window.__CFG = {json.dumps(cfg, ensure_ascii=False)};")
    page.goto((ROOT / "engine" / "index.html").as_uri())
    page.evaluate("Promise.all([document.fonts.load('700 400px Scheherazade', 'بَيْت'), document.fonts.load('900 150px Nunito', 'Mİ')])")
    if not page.evaluate("!!window.seek"):
        raise SystemExit("the engine did not start: " + " | ".join(errors[:4]))
    return pw, browser, page, errors, pages


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("lang", choices=LANGS)
    ap.add_argument("--stills", help="comma-separated seconds")
    ap.add_argument("--range", help="START,END in seconds")
    ap.add_argument("--timeline", action="store_true")
    ap.add_argument("--only", help="comma-separated pictures")
    ap.add_argument("--book", type=int, choices=(1, 2), default=1)
    ap.add_argument("--out", help="folder for the stills")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    pw, browser, page, errors, pages = open_page(args.lang, args.only.split(",") if args.only else None, args.book)
    try:
        info = page.evaluate("window.__film")
        print(f"{args.lang}: {info['duration']:.1f} s")
        if args.timeline:
            for p in info["pages"]:
                print(f"  {p['pic']:<8} open {p['open']:6.2f}  said {p['said']:6.2f}  written {p['written']:6.2f}  end {p['end']:6.2f}  again {p['again']:6.2f}")
        elif args.stills:
            d = Path(args.out) if args.out else OUT / "stills"
            d.mkdir(parents=True, exist_ok=True)
            for t in (float(x) for x in args.stills.split(",")):
                t0 = time.time()
                n = page.evaluate(f"seek({t})")
                f = d / f"{args.lang}_{t:07.2f}.png"
                page.screenshot(path=str(f))
                print(f"{f}  ({n} moments, {time.time() - t0:.1f} s)", flush=True)
        else:
            a, b = (float(x) for x in args.range.split(",")) if args.range else (0.0, info["duration"])
            out = OUT / (f"picturebook{args.book if args.book > 1 else ''}_{args.lang}" + (f"_preview_{a:g}-{b:g}s" if args.range else "") + ".mp4")
            encode(page, info, {i: clip(args.lang, p["pic"]) for i, p in enumerate(pages)}, out, a, min(b, info["duration"]))
            print("Rendered:", out)
        for e in dict.fromkeys(errors):
            print("browser:", e[:1500])
    finally:
        browser.close()
        pw.stop()


if __name__ == "__main__":
    main()
