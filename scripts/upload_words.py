"""Publish the picture book, "first words", in four languages (owner's OK, 2026-12-31).

    python scripts/upload_words.py ar nl en tr [--dry-run]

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
from upload_elifba_brush import channel_titles, stamp  # noqa: E402

STATE = ROOT / "state" / "words_uploads.json"
#: title, about, calm, chapter heading, the five chapters, voice, tags, hashtags
TEXTS = {
    "nl": ("Mijn Eerste Woorden: 20 Woorden Leren | Prentenboek voor Peuters, zonder Muziek",
           "Een prentenboek dat zichzelf schildert! Het penseel schildert een plaatje, je hoort het woord, en dan schrijft het penseel het op de andere bladzijde. "
           "Aan het eind bladert het boek terug en hoor je elk woord nog één keer: kan jouw kind ze al zelf zeggen?",
           "Rustig, zonder muziek, gemaakt voor kinderen van 2 tot 4 jaar.", "Hoofdstukken:",
           ["In huis en speelgoed", "Eten en drinken", "Dieren", "Moskee, lantaarn, palmboom en maan", "Alle woorden nog een keer"],
           "🔊 Stem: gemaakt met kunstmatige intelligentie.",
           ["eerste woorden", "woorden leren", "woordjes leren peuters", "prentenboek", "nederlands leren", "woordenschat", "peuters", "kleuters", "leren praten", "zonder muziek"],
           "#EersteWoorden #Peuters #WoordenLeren #ZonderMuziek"),
    "en": ("My First Words: Learn 20 Words | Picture Book for Toddlers, No Music",
           "A picture book that paints itself! The paintbrush paints a picture, you hear the word, and then the brush writes it on the other page. "
           "At the end the book leafs back and every word is heard once more: can your child already say them?",
           "Calm, no music, made for children aged 2 to 4.", "Chapters:",
           ["At home and toys", "Food and drink", "Animals", "Mosque, lantern, palm tree and moon", "All the words once more"],
           "🔊 Voice: made with artificial intelligence.",
           ["first words", "my first words", "learn words", "toddler words", "picture book", "learn english for kids", "vocabulary for toddlers", "learn to talk", "toddlers", "no music"],
           "#FirstWords #Toddlers #LearnWords #NoMusic"),
    "tr": ("İlk Kelimelerim: 20 Kelime Öğreniyorum | Resimli Kitap | Çocuklar İçin, Müziksiz",
           "Kendi kendini boyayan bir resimli kitap! Fırça bir resim yapar, kelime söylenir, sonra fırça kelimeyi öbür sayfaya yazar. "
           "Sonunda kitabın sayfaları geri çevrilir ve her kelime bir kez daha söylenir: çocuğunuz kelimeleri kendisi söyleyebilir mi?",
           "Sakin, müziksiz, 2-4 yaş arası çocuklar için hazırlanmıştır.", "Bölümler:",
           ["Ev ve oyuncaklar", "Yiyecek ve içecek", "Hayvanlar", "Cami, fener, palmiye ve ay", "Bütün kelimeler bir kez daha"],
           "🔊 Ses: yapay zekâ ile oluşturulmuştur.",
           ["ilk kelimelerim", "kelime öğreniyorum", "çocuklar için kelimeler", "resimli kitap", "konuşmayı öğreniyorum", "türkçe kelimeler", "okul öncesi", "bebekler için", "müziksiz", "çocuklar için"],
           "#İlkKelimelerim #OkulÖncesi #KelimeÖğreniyorum #MuziksizCizgiFilimler"),
    "ar": ("كلماتي الأولى: ٢٠ كلمة للأطفال | كتاب مصوَّر لتعليم الكلمات العربية بدون موسيقى",
           "كتاب مصوَّر يرسم نفسه! ترسم الفرشاة صورة، ثم نسمع الكلمة، ثم تكتبها الفرشاة على الصفحة الأخرى. "
           "وفي النهاية تعود صفحات الكتاب إلى أولها ونسمع كل كلمة مرة أخرى: هل يستطيع طفلك أن يقولها بنفسه؟",
           "هادئ، بدون موسيقى، مصنوع للأطفال من عمر سنتين إلى أربع سنوات.", "الفصول:",
           ["البيت والألعاب", "الطعام والشراب", "الحيوانات", "المسجد والفانوس والنخلة والقمر", "كل الكلمات مرة أخرى"],
           "🔊 الصوت: مولَّد بالذكاء الاصطناعي.",
           ["كلماتي الأولى", "تعليم الكلمات", "كلمات للأطفال", "كتاب مصور", "تعليم العربية للأطفال", "تعليم النطق", "تعليم الأطفال", "بدون موسيقى", "arabic words for kids", "learn arabic for kids"],
           "#كلماتي_الأولى #تعليم_الأطفال #تعليم_العربية #بدون_موسيقى"),
}


def job(lang: str) -> dict:
    from picturebook.render import OUT, open_page
    title, about, calm, head, names, voice, tags, hashes = TEXTS[lang]
    pw, browser, page, _, _ = open_page(lang)
    try:
        film = page.evaluate("window.__film")
    finally:
        browser.close()
        pw.stop()
    p = {q["pic"]: q for q in film["pages"]}
    marks = [0.0, p["apple"]["turn"], p["cat"]["turn"], p["mosque"]["turn"], p["moon"]["again"] - 0.5]
    text = "\n".join([about, "", calm, "", head, *(f"{stamp(t)} {n}" for t, n in zip(marks, names)), "", voice, "", hashes])
    return dict(video=OUT / f"picturebook_{lang}.mp4", title=title, text=text, tags=tags)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    from yt_audio_filter.uploader import authenticate_youtube, set_thumbnail, upload_with_explicit_metadata
    dry = "--dry-run" in sys.argv
    done = json.loads(STATE.read_text()) if STATE.exists() else {}
    yt = None if dry else authenticate_youtube()
    for lang in [a for a in sys.argv[1:] if not a.startswith("--")]:
        j = job(lang)
        assert len(j["title"]) <= 100 and len(j["text"].encode("utf-8")) < 5000, j["title"]
        thumb = j["video"].with_name(j["video"].stem + "_thumb.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.5", "-i", str(j["video"]), "-frames:v", "1",
                        "-vf", "scale=1280:720:flags=lanczos", "-q:v", "2", str(thumb)], check=True)
        if dry:
            print(f"=== {lang} ({len(j['title'])}) {j['title']}\n{j['text']}\n")
            continue
        vid = done.get(lang) or channel_titles(yt).get(j["title"])
        if vid:
            print(f"SKIP {lang}: already on the channel as {vid}", flush=True)
            continue
        try:
            vid = upload_with_explicit_metadata(j["video"], j["title"], j["text"], j["tags"], category_id="27", privacy="public", playlist_id=None)
        except Exception as e:  # noqa: BLE001 - the upload limit, or a failure to look at
            print(f"STOPPED at {lang}: {e}", flush=True)
            return 1
        done[lang] = vid
        STATE.write_text(json.dumps(done, indent=1))
        print(f"UPLOADED {lang}: {vid}", flush=True)
        yt.videos().update(part="snippet", body={"id": vid, "snippet": {"title": j["title"], "description": j["text"], "tags": j["tags"],
                           "categoryId": "27", "defaultLanguage": lang, "defaultAudioLanguage": lang}}).execute()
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
