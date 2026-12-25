"""Publish the brush ("paper", voice B) versions of Elif-Ba ders 1-5 (owner's OK, 2026-12-24).

    python scripts/upload_elifba_brush.py --dry-run     # titles, descriptions, thumbnails; nothing is sent
    python scripts/upload_elifba_brush.py               # upload what is not on the channel yet

Safe to rerun: before every upload the channel's own list is read back and a title that
is already there is skipped, and each finished upload is written to
``state/elifba_brush_uploads.json``. It stops at YouTube's daily upload limit; run it
again the next day for the rest. The shuffled harakat lesson (3b, ``N7cRWyYhb6w``) went
up on 2026-12-13 and is not in this list; the numbers are a series of their own.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

OUT = ROOT / "output" / "elifba"
STATE = ROOT / "state" / "elifba_brush_uploads.json"
PLAYLIST = "PLdYHA_TLuNaM"
TAIL = " | Çocuklar İçin, Müziksiz"
CALM = "Sakin, müziksiz, küçük çocuklar için hazırlanmıştır."
TAGS = ["Elif-Ba", "Elif Ba", "Elifba", "Kuran öğreniyorum", "Kuran harfleri", "Arapça harfler", "arap harfleri",
        "harf yazma", "suluboya", "müziksiz", "çocuklar için", "Muziksiz Cizgi Filimler"]

_SANDWICH = ("Her harf fırçayla kâğıda yavaşça yazılır, sonra adı söylenir; çocuğunuz tekrar etsin diye kısa bir "
             "duraklama olur ve harf bir kez daha söylenir. ")
_HAREKE = ("Harfler kâğıtta hazır durur; fırça yalnızca harekeyi ekler: önce üstün, sonra esre, sonra ötre. Her hece "
           "yazılınca okunur, ardından üçü birlikte bir kez daha okunur ve fırça okunan harfi gösterir. ")

#: lesson, title, what happens in it, extra tags, extra hashtag, thumbnail second
LESSONS = [
    ("harfler_1", "Elif-Ba 1. Ders: Harfler, Fırçayla (1. Bölüm)",
     "Kur'an harflerinin ilk yarısını suluboya ile öğreniyoruz: elif'ten sad'a, 14 harf. " + _SANDWICH,
     ["harfler", "Arap alfabesi"], "ArapçaHarfler", 32.18),
    ("harfler_2", "Elif-Ba 1. Ders: Harfler, Fırçayla (2. Bölüm)",
     "Kur'an harflerinin ikinci yarısını suluboya ile öğreniyoruz: dad'dan ye'ye, 14 harf. " + _SANDWICH,
     ["harfler", "Arap alfabesi"], "ArapçaHarfler", 105.45),
    ("karisik_1", "Elif-Ba 1b. Ders: Karışık Harfler, Fırçayla (1. Bölüm)",
     "1. dersin tekrarı, bu kez harfler karışık sırayla: ilk 14 harf. " + _SANDWICH,
     ["harfler", "karışık harfler", "harf tekrarı"], "ArapçaHarfler", 62.07),
    ("karisik_2", "Elif-Ba 1b. Ders: Karışık Harfler, Fırçayla (2. Bölüm)",
     "1. dersin tekrarı, bu kez harfler karışık sırayla: kalan 14 harf. " + _SANDWICH,
     ["harfler", "karışık harfler", "harf tekrarı"], "ArapçaHarfler", 164.91),
    ("kelime", "Elif-Ba 2. Ders: Harfler ve Kelimeler, Fırçayla",
     "Her harf önce tek başına yazılır, sonra üç kelimenin içindeki yerine: kelimenin başına, ortasına ve sonuna. "
     "Kelimeler harf harf okunur; fırça okunan harfi gösterir, böylece çocuğunuz takip edebilir. ",
     ["harflerin yazılışı", "başta ortada sonda"], "ArapçaHarfler", 52.26),
    ("harekeler_1", "Elif-Ba 3. Ders: Harekeler, Fırçayla (1. Bölüm)",
     "Üstün, esre ve ötreyi öğreniyoruz: elif'ten sad'a, 14 harf. " + _HAREKE,
     ["harekeler", "üstün esre ötre", "harekeli harfler"], "Harekeler", 48.67),
    ("harekeler_2", "Elif-Ba 3. Ders: Harekeler, Fırçayla (2. Bölüm)",
     "Üstün, esre ve ötreyi öğreniyoruz: dad'dan ye'ye, 14 harf. " + _HAREKE,
     ["harekeler", "üstün esre ötre", "harekeli harfler"], "Harekeler", 215.69),
    ("yazilis", "Elif-Ba 4. Ders: Kelime Yazalım, Fırçayla",
     "On bir kısa kelime fırçayla yazılır: sağdan sola, önce gövde, sonra noktalar, en son üstünler. Sonra kelime "
     "hece hece okunur ve fırça okunan heceyi gösterir. ",
     ["kelime okuma", "heceleme", "üstün"], "KelimeOkuma", 83.81),
    ("harekeli", "Elif-Ba 5. Ders: Harekelerle Okuyalım, Fırçayla",
     "Üstün, esre ve ötre artık karışık: önce üçer heceli on satır, sonra üç kelime (اَمِنَ، سُبُلَ، وَطُبِعَ). "
     "Satırlarda fırça yalnızca harekeleri ekler, kelimeleri baştan sona yazar; okunan heceyi de gösterir. ",
     ["harekeler", "üstün esre ötre", "kelime okuma"], "Harekeler", 47.06),
]


def stamp(t: float) -> str:
    return f"{int(t) // 60}:{int(t) % 60:02d}"


def describe(lesson: str, title: str, about: str, hashtag: str) -> str:
    chapters = json.loads((OUT / f"elifba_{lesson}_paper_voiceb.timeline.json").read_text(encoding="utf-8"))["chapters"]
    return "\n".join([
        title, "", about + CALM, "", "Bölümler:", *(f"{stamp(c['t'])} {c['title']}" for c in chapters), "",
        "🔊 Harf ve hece sesleri: yapay zekâ ile oluşturulmuş çocuk sesi.",
        "📖 Besmele: Osman Şahin, Diyanet Kur'an-ı Kerim Portalı",
        "📚 Kaynak kitap: Diyanet Elif-Ba (2024).", "",
        f"#ElifBa #KuranÖğreniyorum #{hashtag} #MuziksizCizgiFilimler"])


def thumbnail(lesson: str, t: float) -> Path:
    out = OUT / f"elifba_{lesson}_paper_voiceb_thumb.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(OUT / f"elifba_{lesson}_paper_voiceb.mp4"),
                    "-frames:v", "1", "-vf", "scale=1280:720:flags=lanczos", "-q:v", "2", str(out)], check=True)
    return out


def channel_titles(yt) -> dict:
    """{title: id} of every upload on the channel, read from YouTube itself."""
    ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    uploads, found, page = ch["contentDetails"]["relatedPlaylists"]["uploads"], {}, None
    while True:
        r = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=50, pageToken=page).execute()
        for i in r["items"]:
            found[i["snippet"]["title"].strip()] = i["snippet"]["resourceId"]["videoId"]
        page = r.get("nextPageToken")
        if not page:
            return found


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    from yt_audio_filter.uploader import authenticate_youtube, set_thumbnail, upload_with_explicit_metadata

    done = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    yt = None if args.dry_run else authenticate_youtube()
    for lesson, name, about, tags, hashtag, at in LESSONS:
        title, text, thumb = name + TAIL, describe(lesson, name, about, hashtag), thumbnail(lesson, at)
        assert len(title) <= 100 and len(text.encode("utf-8")) < 5000, title
        if args.dry_run:
            print(f"=== {lesson} ({len(title)} chars): {title}\n{text}\n")
            continue
        there = channel_titles(yt)
        vid = done.get(lesson) or there.get(title)
        if vid:
            print(f"SKIP {lesson}: already on the channel as {vid}", flush=True)
        else:
            try:
                vid = upload_with_explicit_metadata(OUT / f"elifba_{lesson}_paper_voiceb.mp4", title, text, TAGS + tags,
                                                    category_id="27", privacy="public", playlist_id=PLAYLIST)
            except Exception as e:  # noqa: BLE001 - the daily limit, or a failure to look at; never retried blindly
                print(f"STOPPED at {lesson}: {e}", flush=True)
                return 1
            print(f"UPLOADED {lesson}: {vid}", flush=True)
            done[lesson] = vid
            STATE.write_text(json.dumps(done, indent=1), encoding="utf-8")
            # the languages, as on the other Elif-Ba videos (an update replaces the whole snippet)
            yt.videos().update(part="snippet", body={"id": vid, "snippet": {
                "title": title, "description": text, "tags": TAGS + tags, "categoryId": "27",
                "defaultLanguage": "tr", "defaultAudioLanguage": "tr"}}).execute()
        if done.get(lesson) != vid:
            done[lesson] = vid
            STATE.write_text(json.dumps(done, indent=1), encoding="utf-8")
        for wait in (20, 60, 120):              # right after an upload YouTube may refuse the picture
            time.sleep(wait)
            if set_thumbnail(yt, vid, thumb):
                print(f"  thumbnail set on {vid}", flush=True)
                break
        else:
            print(f"  THUMBNAIL MISSING on {vid}", flush=True)
    print("DONE" if not args.dry_run else "dry run only")
    return 0


if __name__ == "__main__":
    sys.exit(main())
