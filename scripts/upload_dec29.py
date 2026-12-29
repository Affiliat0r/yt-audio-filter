"""Publish ders 4 and 5 with Diyanet's recordings and the number trains (owner's OK, 2026-12-29).

    python scripts/upload_dec29.py yazilis harekeli nl en tr [--dry-run]

Safe to rerun: a title already on the channel is skipped.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "scripts")]
from upload_elifba_brush import CALM, PLAYLIST, TAGS, TAIL, channel_titles, stamp  # noqa: E402

ELIFBA, NUMBERS = ROOT / "output" / "elifba", ROOT / "output" / "numbers"
STATE = ROOT / "state" / "dec29_uploads.json"
_HAREKE = ("Harfler kâğıtta hazır durur; fırça yalnızca harekeyi ekler: önce üstün, sonra esre, sonra ötre. Her hece "
           "yazılınca okunur, ardından üçü birlikte bir kez daha okunur ve fırça okunan harfi gösterir. ")
_H3 = ["harekeler", "üstün esre ötre", "harekeli harfler"]
#: lesson: title, text, tags, hashtag, thumbnail second
LESSONS = {
    "harekeler_p1": ("Elif-Ba 3. Ders: Harekeler, Fırçayla (1. Bölüm)", "Üstün, esre ve ötreyi öğreniyoruz: ilk 10 harf. " + _HAREKE, _H3, "Harekeler", None),
    "harekeler_p2": ("Elif-Ba 3. Ders: Harekeler, Fırçayla (2. Bölüm)", "Üstün, esre ve ötreyi öğreniyoruz: sonraki 9 harf. " + _HAREKE, _H3, "Harekeler", None),
    "harekeler_p3": ("Elif-Ba 3. Ders: Harekeler, Fırçayla (3. Bölüm)", "Üstün, esre ve ötreyi öğreniyoruz: son 9 harf. " + _HAREKE, _H3, "Harekeler", None),
    "yazilis": ("Elif-Ba 4. Ders: Kelime Yazalım, Fırçayla",
                "On kısa kelime fırçayla yazılır: sağdan sola, önce gövde, sonra noktalar, en son üstünler. Sonra kelime "
                "yavaşça okunur ve fırça okunan harfi gösterir. ", ["kelime okuma", "heceleme", "üstün"], "KelimeOkuma", 83.6),
    "harekeli": ("Elif-Ba 5. Ders: Harekelerle Okuyalım, Fırçayla",
                 "Üstün, esre ve ötre artık karışık: önce üçer heceli on satır, sonra iki kelime (اَمِنَ، سُبُلَ). Satırlarda "
                 "fırça yalnızca harekeleri ekler, kelimeleri baştan sona yazar; okunan harfi de gösterir. ",
                 ["harekeler", "üstün esre ötre", "kelime okuma"], "Harekeler", 48.2),
}
TRAINS = {
    "nl": ("De Cijfertrein: Tellen tot 20 | Cijfers Leren voor Kleuters, zonder Muziek",
           "Daar komt de cijfertrein! Het penseel schildert achter de locomotief steeds een nieuwe wagon, met precies zoveel dingen erop: 1 appel, "
           "2 peren, 3 pruimen ... tot 20. Dan schildert het penseel het cijfer en hoor je het. Aan het eind rijdt de hele trein voorbij: "
           "kan jouw kind de cijfers zelf al noemen?", "Rustig, zonder muziek, gemaakt voor jonge kinderen.", "Hoofdstukken:", "{} tot {}",
           "De hele trein rijdt voorbij", "🔊 Stem: gemaakt met kunstmatige intelligentie.",
           ["tellen tot 20", "leren tellen", "cijfers leren", "getallen", "cijfertrein", "tellen voor kleuters", "cijfers schrijven", "peuters", "kleuters", "zonder muziek"],
           "#LerenTellen #TellenTot20 #Kleuters #ZonderMuziek", 187.5),
    "en": ("The Number Train: Count to 20 | Learn Numbers for Toddlers, No Music",
           "Here comes the number train! Behind the engine the paintbrush paints one new wagon after another, with exactly that many things on top: "
           "1 apple, 2 pears, 3 plums ... up to 20. Then it paints the number and you hear it. At the end the whole train rolls by: can your child "
           "already name the numbers?", "Calm, no music, made for young children.", "Chapters:", "{} to {}", "The whole train rolls by",
           "🔊 Voice: made with artificial intelligence.",
           ["count to 20", "counting", "learn numbers", "numbers 1 to 20", "number train", "counting for toddlers", "number writing", "preschool", "toddlers", "no music"],
           "#CountTo20 #LearnNumbers #Toddlers #NoMusic", 192.0),
    "tr": ("Sayı Treni: 20'ye Kadar Sayalım | Sayıları Öğreniyorum | Çocuklar İçin, Müziksiz",
           "Sayı treni geliyor! Fırça lokomotifin arkasına hep yeni bir vagon boyar; üstünde tam o kadar şey vardır: 1 elma, 2 armut, 3 erik ... "
           "20'ye kadar. Sonra fırça sayıyı yazar ve sayı söylenir. Sonunda bütün tren geçer: çocuğunuz sayıları kendisi söyleyebilir mi?",
           "Sakin, müziksiz, küçük çocuklar için hazırlanmıştır.", "Bölümler:", "{}-{}", "Bütün tren geçiyor", "🔊 Ses: yapay zekâ ile oluşturulmuştur.",
           ["20'ye kadar sayma", "sayılar", "sayıları öğreniyorum", "sayı treni", "saymayı öğreniyorum", "rakamlar", "rakam yazma", "okul öncesi", "müziksiz", "çocuklar için"],
           "#Sayılar #SayılarıÖğreniyorum #OkulÖncesi #MuziksizCizgiFilimler", 187.8),
    "ar": ("قطار الأرقام: العد من ١ إلى ٢٠ | تعليم الأرقام العربية للأطفال بدون موسيقى",
           "وصل قطار الأرقام! ترسم الفرشاة خلف القاطرة عربة جديدة في كل مرة، وفوقها العدد نفسه من الأشياء: تفاحة واحدة، ثم حبتا كمثرى، ثم ثلاث حبات برقوق ... "
           "حتى العشرين. ثم تكتب الفرشاة الرقم ونسمع اسمه. وفي النهاية يمر القطار كله: هل يستطيع طفلك أن يسمي الأرقام بنفسه؟",
           "هادئ، بدون موسيقى، مصنوع للأطفال الصغار.", "الفصول:", "من {} إلى {}", "القطار كله يمر", "🔊 الصوت: مولَّد بالذكاء الاصطناعي.",
           ["تعليم الأرقام", "الأرقام العربية", "العد إلى 20", "الأرقام للأطفال", "قطار الأرقام", "تعليم الأطفال", "كتابة الأرقام", "بدون موسيقى", "arabic numbers", "arabic numbers for kids"],
           "#تعليم_الأرقام #الأرقام_العربية #أطفال #بدون_موسيقى", 188.0),
}


def job(key: str) -> dict:
    if key in LESSONS:
        name, about, tags, hashtag, at = LESSONS[key]
        base = ELIFBA / f"elifba_{key}_paper"
        tl = json.loads(base.with_suffix(".timeline.json").read_text(encoding="utf-8"))
        if at is None:                        # the second sheet, all three harakat painted and pointed at
            sc = [s for s in tl["scenes"] if s["type"] == "triple"][1]
            at = [a["t"] for a in tl["audio"] if sc["start"] <= a["t"] < sc["end"]][3] + 0.5
        text = "\n".join([name, "", about + CALM, "", "Bölümler:", *(f"{stamp(c['t'])} {c['title']}" for c in tl["chapters"]), "",
                          "🔊 Harf ve kelime sesleri: Diyanet İşleri Başkanlığı, Kur'an-ı Kerim Portalı (Elif-Ba).",
                          "📖 Besmele: Osman Şahin, Diyanet Kur'an-ı Kerim Portalı", "📚 Kaynak kitap: Diyanet Elif-Ba (2024).", "",
                          f"#ElifBa #KuranÖğreniyorum #{hashtag} #MuziksizCizgiFilimler"])
        return dict(video=base.with_suffix(".mp4"), title=name + TAIL, text=text, tags=TAGS + tags, lang="tr", at=at, playlist=PLAYLIST)
    from counting.train import open_page
    title, about, calm, parts, span, last, voice, tags, hashes, at = TRAINS[key]
    pw, browser, page, _ = open_page(key, 20)
    try:
        film = page.evaluate("window.__film")
    finally:
        browser.close()
        pw.stop()
    end = {c["n"]: c["end"] for c in film["cells"]}
    marks = [(0.0, span.format(1, 5)), *((end[a - 1] + 0.6, span.format(a, a + 4)) for a in (6, 11, 16)), (film["depart"], last)]
    text = "\n".join([about, "", calm, "", parts, *(f"{stamp(t)} {n}" for t, n in marks), "", voice, "", hashes])
    return dict(video=NUMBERS / f"train_{key}.mp4", title=title, text=text, tags=tags, lang=key, at=at, playlist=None)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    from yt_audio_filter.uploader import authenticate_youtube, set_thumbnail, upload_with_explicit_metadata

    dry = "--dry-run" in sys.argv
    done = json.loads(STATE.read_text()) if STATE.exists() else {}
    yt = None if dry else authenticate_youtube()
    for key in [a for a in sys.argv[1:] if not a.startswith("--")]:
        j = job(key)
        assert len(j["title"]) <= 100 and len(j["text"].encode("utf-8")) < 5000, j["title"]
        thumb = j["video"].with_name(j["video"].stem + "_thumb.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{j['at']:.2f}", "-i", str(j["video"]), "-frames:v", "1",
                        "-vf", "scale=1280:720:flags=lanczos", "-q:v", "2", str(thumb)], check=True)
        if dry:
            print(f"=== {key} ({len(j['title'])}) {j['title']}\n{j['text']}\n")
            continue
        vid = done.get(key) or channel_titles(yt).get(j["title"])
        if vid:
            print(f"SKIP {key}: already on the channel as {vid}", flush=True)
            continue
        try:
            vid = upload_with_explicit_metadata(j["video"], j["title"], j["text"], j["tags"], category_id="27", privacy="public",
                                                playlist_id=j["playlist"])
        except Exception as e:  # noqa: BLE001 - the upload limit, or a failure to look at
            print(f"STOPPED at {key}: {e}", flush=True)
            return 1
        done[key] = vid
        STATE.write_text(json.dumps(done, indent=1))
        print(f"UPLOADED {key}: {vid}", flush=True)
        yt.videos().update(part="snippet", body={"id": vid, "snippet": {"title": j["title"], "description": j["text"], "tags": j["tags"],
                           "categoryId": "27", "defaultLanguage": j["lang"], "defaultAudioLanguage": j["lang"]}}).execute()
        ok = False
        for wait in (15, 45, 90):
            time.sleep(wait)
            ok = set_thumbnail(yt, vid, thumb)
            if ok:
                break
        print("  thumbnail", "set" if ok else "MISSING", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
