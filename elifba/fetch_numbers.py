"""Human recordings of the numbers 1-20 in Dutch, Turkish and English, from Wikimedia
Commons, for the numbers videos (owner, 2026-12-19). They are re-voiced as voice B
(``elifba/dub.py``) like every other clip, so mixing speakers within a language is fine:
the child's voice is the same throughout.

    python -m elifba.fetch_numbers         # -> elifba/audio/numbers/<lang>/<n>.<ext>

Every file is CC BY or CC BY-SA; who recorded what, under which licence, is written to
``elifba/data/numbers_sources.json`` so the description can credit them.

* nl: Commons' Dutch pronunciation files ``Nl-<word>.ogg`` (Lingua Libre has only
  11 of the 20 from one speaker)
* tr: Lingua Libre, speaker ToprakM (all 20)
* en: Lingua Libre, speaker "Back ache" (all 20)
"""

from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request

from elifba.storyboard import AUDIO, ROOT

UA = {"User-Agent": "elifba-numbers/0.1 (educational video renderer)"}
API = "https://commons.wikimedia.org/w/api.php"
OUT = AUDIO / "numbers"
SOURCES = ROOT / "data" / "numbers_sources.json"

WORDS = {
    "nl": "één twee drie vier vijf zes zeven acht negen tien elf twaalf dertien veertien "
          "vijftien zestien zeventien achttien negentien twintig".split(),
    "tr": ["bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz", "on", "on bir", "on iki",
           "on üç", "on dört", "on beş", "on altı", "on yedi", "on sekiz", "on dokuz", "yirmi"],
    "en": "one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
          "fifteen sixteen seventeen eighteen nineteen twenty".split(),
}


def title_of(lang: str, word: str) -> str:
    if lang == "nl":
        return f"File:Nl-{word}.ogg"
    if lang == "tr":
        return f"File:LL-Q256 (tur)-ToprakM-{word}.wav"
    return f"File:LL-Q1860 (eng)-Back ache-{word}.wav"


def api(params: dict) -> dict:
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json"})
    for i in range(6):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60))
        except Exception:                        # 429 / busy: back off
            time.sleep(15 * (i + 1))
    raise RuntimeError(f"Commons API failed: {params}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sources = json.loads(SOURCES.read_text(encoding="utf-8")) if SOURCES.exists() else {}
    for lang, words in WORDS.items():
        titles = [title_of(lang, w) for w in words]
        d = api({"action": "query", "titles": "|".join(titles), "prop": "imageinfo",
                 "iiprop": "url|user|extmetadata"})
        info = {}
        for p in d["query"]["pages"].values():
            if "imageinfo" not in p:
                raise SystemExit(f"missing on Commons: {p['title']}")
            ii = p["imageinfo"][0]
            info[p["title"]] = ii
        # the API normalises titles (underscores, first letter); match them back
        norm = {t["from"]: t["to"] for t in d["query"].get("normalized", [])}
        for n, (w, t) in enumerate(zip(words, titles), 1):
            ii = info[norm.get(t, t)]
            url = ii["url"].split("?", 1)[0]
            ext = url.rsplit(".", 1)[-1]
            dst = OUT / lang / f"{n}.{ext}"
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists():
                for i in range(10):
                    try:
                        data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
                        break
                    except Exception:            # 429: Commons asks for patience
                        time.sleep(60 * (i + 1))
                else:
                    raise RuntimeError(f"download failed: {url}")
                dst.write_bytes(data)
                time.sleep(4)
            meta = ii["extmetadata"]
            sources[f"{lang}/{n}"] = {
                "word": w, "file": str(dst.relative_to(ROOT)).replace("\\", "/"),
                "title": norm.get(t, t), "page": ii.get("descriptionurl"),
                "author": ii["user"], "license": meta.get("LicenseShortName", {}).get("value"),
            }
            print(lang, n, w, "->", dst.name, "|", ii["user"], "|", sources[f"{lang}/{n}"]["license"], flush=True)
    SOURCES.write_text(json.dumps(sources, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main()
