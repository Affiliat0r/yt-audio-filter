"""Turn a lesson into a timed script for one toddler video.

The audience is about three years old. What the owner asked for, after seeing
richer versions: just the letters — each one shown and said, with pauses in
between — a whole lesson in one video of five minutes at most. No prompts, no quiz.

Lessons follow the printed Diyanet Elif-Ba (2024), the owner's reference: 1. the
letters (by name), 2. the letters inside words (at the start, middle and end;
one video of about eleven minutes — Diyanet spells each word letter by letter,
and the owner wanted it in one piece rather than three), 3. harekeler — every letter with all three harakat at once,
اَ اِ اُ, as the book's table shows them. (A fetha-only lesson, the order of
Diyanet's web course, is kept as ``fetha`` but is not part of the series.)
4. reading words of three fetha syllables; 5. reading with mixed harakat —
syllable rows, then the few words Diyanet has that use only short harakat.
1b repeats the letters out of order, as a quiz (the owner asked for it on
2026-11-21): each letter waits in silence before its name is said, so a child
can name it first. There is still no comparison quiz between letters.

* one letter on screen at a time, very large, with its own colour;
* the only voice is Diyanet's human recording of each letter's name (and the
  recited besmele) — no narrator;
* each name is heard twice, each time followed by a pause long enough for a
  small child to say it back;
* a reed pen (kalem) taps the letter as its name is said — no character, no face.

The output is plain data — scenes with start/end times, the audio to place, and
"beats" that tell the page when a sound starts. ``engine/engine.js`` draws it;
``render.py`` films it.
"""

from __future__ import annotations

import json
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from elifba.curriculum import JE, unit_damme, unit_fetha, unit_harfler, unit_kesra

ROOT = Path(__file__).resolve().parent
AUDIO = ROOT / "audio"
BESMELE = AUDIO / "quran" / "besmele_osmansahin.mp3"

APPEAR = 1.3        # the camera glides to the next tulip, it blooms, the letter rises
#: The paper style: a fresh sheet slides in (0.7 s), the brush paints the letter and
#: its hareke and goes back to rest (2.3 s), then 0.2 s of stillness. Only then does
#: the silence for the child to answer (GUESS) start: the letter must be finished first.
APPEAR_PAPER = 3.2
PAINT_START, PAINT_END = 0.75, 2.75     # within APPEAR_PAPER: when the brush paints
#: Slow, measured writing (owner, 2026-12-12: "the writing should be slow and measured
#: so the formation of the letter is clear"): each letter gets the time its own painting
#: takes at that pace, measured once from the engine by ``python -m elifba.paint_times``
#: (rerun it whenever the brush's speed or the letters' size changes). A lesson then
#: shows as many letters as fit in five minutes.
PAINT_TIMES_FILE = ROOT / "data" / "paint_times.json"
PAINT_TIMES: Dict[str, float] = (json.loads(PAINT_TIMES_FILE.read_text(encoding="utf-8"))
                                 if PAINT_TIMES_FILE.exists() else {})
SHEET_IN = 0.6                          # the fresh sheet slides in before the brush starts
SETTLE = 0.4                            # the brush back at rest, then the silence


#: The 3D brush (2026-12-13) leaves its rest as the sheet starts to slide in, so it reaches
#: the ink while the sheet settles.
BRUSH_LEAD = 0.15


def paint_seconds(text: str) -> float:
    """The brush's whole performance for one letter: rest, ink, strokes, rest."""
    v = PAINT_TIMES.get(text, 8.0)
    return v["total"] if isinstance(v, dict) else v


def paint_until_last(text: str) -> float:
    """From the brush leaving its rest to its last stroke: the letter is finished then."""
    v = PAINT_TIMES.get(text, 8.0)
    return v["last"] if isinstance(v, dict) else v
PAUSE = 2.2         # silence after each hearing: time to say it back (the last one ends
                    # with the letter flying up into the bunting)
HEARINGS = 2        # how many times each name is said
MAX_SECONDS = 300   # the owner's limit ...
#: ... except where the owner chose a longer single video over several parts
LESSON_MAX_SECONDS = {"kelime": 720}

#: One warm, distinct colour per letter, cycling. Readable on the cream card.
PALETTE = ["#E4572E", "#1C7CB8", "#2A9D5B", "#8E44AD", "#E08E0B", "#C2185B", "#00897B"]

#: Diyanet's (and the printed Elif-Ba's) heavy letters, marked with a red rim.
HEAVY = set("خصضطظغق")

#: Chapter marks for the description, one per row of seven (YouTube wants >= 10 s each).
CHAPTER_EVERY = 7

#: The colour of a hareke on the card: one fixed colour, so the eye goes to the new mark.
MARK_COLOR = "#E4572E"
#: Lessons that teach a mark draw the letters themselves in one calm ink.
INK = "#2E3A59"

#: One colour per hareke, the same in every letter, so each mark is recognised by colour too.
HARAKAT_COLORS = {"fetha": "#E4572E", "kesra": "#1C7CB8", "damme": "#2A9D5B"}
TRIPLE_GAP = 1.3    # after each of the three sounds: time to say it back
GUESS = 3.0         # ders 1b: the letter waits in silence, for the child to name it first
#: The paper style (owner, 2026-12-13): the pause is sandwiched between two hearings,
#: "ta ... pause ... ta", then the next letter. No silence before the first hearing.
SANDWICH_PAUSE = 3.0
AFTER_SECOND = 1.0  # after the second hearing, before the next sheet slides in
WORD_GAP = 0.9      # after each spelled word (they are long already: 3.5-5 s)


#: whose voice says the paper lessons' letters and words: "diyanet" (the recordings) or
#: "tts" (Arabic text-to-speech, tts_arabic.py; owner, 2026-12-19). render.py sets it.
ARABIC_VOICE = "diyanet"
#: the style being timed; episode() sets it. Ders 5's words are built differently on paper
STYLE = "garden"

#: when each syllable starts in Diyanet's word recordings (elifba/word_onsets.py)
ONSETS_FILE = ROOT / "data" / "word_onsets.json"
WORD_ONSETS: Dict[str, list] = json.loads(ONSETS_FILE.read_text(encoding="utf-8")) if ONSETS_FILE.exists() else {}


def human_onsets(word: str) -> list:
    """The brush is under the first letter as the word begins, then follows the voice."""
    return [0.0] + WORD_ONSETS[word][1:]


def name_sound(letter: str) -> Path:
    """The letter's name: Diyanet's recording ("Elif", "Bâ", ...) or the Arabic TTS one."""
    if ARABIC_VOICE == "tts":
        from elifba.tts_arabic import name_file
        return name_file(letter)
    return AUDIO / "elifba" / "harfler" / "harfler" / f"btn_{JE.index(letter) + 1}.mp3"


def color_of(letter: str) -> str:
    return PALETTE[JE.index(letter) % len(PALETTE)]


@lru_cache(maxsize=None)
def duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


class Script:
    """A cursor over time that collects scenes, audio placements and beats."""

    def __init__(self) -> None:
        self.t = 0.0
        self.scenes: List[Dict] = []
        self.audio: List[Dict] = []
        self.beats: List[Dict] = []
        self.chapters: List[Dict] = []

    def play(self, path: Path, target: Optional[str] = None, kind: str = "voice") -> float:
        """Place a sound at the cursor, advance past it; returns its start."""
        start, dur = self.t, duration(path)
        self.audio.append({"t": round(start, 3), "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                           "dur": round(dur, 3), "kind": kind})
        if target:
            self.beats.append({"t": round(start, 3), "dur": round(dur, 3), "target": target})
        self.t += dur
        return start

    def wait(self, seconds: float) -> None:
        self.t += seconds

    def open_scene(self, kind: str, **props) -> Dict:
        scene = {"type": kind, "start": round(self.t, 3), **props}
        self.scenes.append(scene)
        return scene

    def close_scene(self, scene: Dict) -> None:
        scene["end"] = round(self.t, 3)


def base_letter(text: str) -> str:
    """The letter without its harakat. A tatweel stays: Diyanet writes ha as هـ."""
    return "".join(ch for ch in text if not ("ً" <= ch <= "ْ" or ch in "ٰ۪ٖ"))


#: Per spelled-word recording, when each letter name is said (see spelling.py).
SPELLING_FILE = ROOT / "data" / "spelling.json"
SPELLING: Dict[str, list] = json.loads(SPELLING_FILE.read_text(encoding="utf-8")) if SPELLING_FILE.exists() else {}


def harfler_items() -> List[Dict]:
    """Lesson 1: every letter, by name, in alphabet order."""
    return [{"text": l, "letter": l, "sound": name_sound(l)} for l in JE]


def fetha_items() -> List[Dict]:
    """Lesson 2: every letter with fetha, in Diyanet's order — thin letters, then thick.

    Diyanet's web course writes ya-with-fetha as dotless ىَ; the printed 2024
    Elif-Ba (the owner's reference) writes يَ, the normal spelling with a vowel.
    The card follows the book; the recording is the same.
    """
    folder = AUDIO / "elifba" / "fetha" / "fetha"
    items = []
    for group in unit_fetha()[0]["groups"]:
        for row in group["rows"]:
            for tile in row["tiles"]:
                text = "يَ" if tile["arabic"] == "ىَ" else tile["arabic"]
                items.append({"text": text, "letter": base_letter(tile["arabic"]) or tile["arabic"],
                              "sound": folder / f"{tile['sound']}.mp3", "group": group["title"]})
    return items


def _recordings(unit) -> Dict[str, tuple]:
    """letter -> (text as Diyanet writes it, recording) for one of Diyanet's hareke units."""
    les = unit()[0]
    folder = AUDIO / "elifba" / les["chapter"] / les["lesson"]
    out = {}
    for group in les["groups"]:
        for row in group["rows"]:
            for tile in row["tiles"]:
                out[base_letter(tile["arabic"])] = (tile["arabic"], folder / f"{tile['sound']}.mp3")
    return out


def harekeler_items() -> List[Dict]:
    """Lesson 3 of the printed Elif-Ba: every letter, in alphabet order, with fetha,
    kesra and damme together — read right to left, اَ اِ اُ. Each recording comes
    from Diyanet's own unit for that hareke. Ya is written dotted (يَ يِ يُ) as in
    the book."""
    units = {"fetha": _recordings(unit_fetha), "kesra": _recordings(unit_kesra), "damme": _recordings(unit_damme)}
    items = []
    for letter in JE:
        forms = []
        for hareke, rec in units.items():
            text, sound = rec[letter]
            if ARABIC_VOICE == "tts":
                from elifba.tts_syllables import syllable_file
                sound = syllable_file(letter, hareke)
            if letter == "ى":
                text = "ي" + text[1:]
            forms.append({"text": text, "sound": sound, "hareke": hareke})
        items.append({"text": letter, "letter": letter, "forms": forms})
    return items


def kelime_items(part: int) -> List[Dict]:
    """Lesson 2: each letter on its own, then in three words — at the start, in the
    middle, at the end — with the letter picked out in each word.

    The words and their recordings are Diyanet's ("Harfler ve Şekilleri"); each
    recording spells its word letter by letter. The letter on its own is named
    with the same recording as lesson 1 (Diyanet's own recording of alif here
    says "hemze"). Diyanet's extra hamza rows and repeated peltek rows are left
    out: the book's table is the 28 letters. ``part`` 0 is all of them; 1-3 split
    them ا-ر, ز-غ, ف-ى for videos under five minutes (not used: the owner chose one)."""
    sek = unit_harfler()[3]
    folder = AUDIO / "elifba" / "harfler" / "sekilleri"
    rows: Dict[str, list] = {}
    for group in sek["groups"]:
        for row in group["rows"]:
            first = row["tiles"][0]["arabic"].strip("{}")
            if first == "ء" or first in rows:
                continue
            rows[first] = row["tiles"]
    letters = {0: JE, 1: JE[:10], 2: JE[10:19], 3: JE[19:]}[part]
    return [{"text": l, "letter": l, "sound": name_sound(l),
             "words": [{"text": t["arabic"], "sound": folder / f"{t['sound']}.mp3"} for t in rows[l][1:]]}
            for l in letters]


#: Words from Diyanet's fetha Uygulama left out of the reading lesson: their meanings
#: do not belong in a lesson for small children, even before the child understands them.
UNSUITABLE_WORDS = {"لَعَنَ", "كَفَرَ", "سَقَرَ", "غَضَبَ", "ضَرَبَ", "مَكَرَ", "جَرَمَ", "بَطَشَ", "نَكَصَ", "غَلَظَ",
                    "زَعَمَ", "رَفَثَ"}
SYLLABLE_GAP = 0.3   # between the syllables of a word as they are said one by one
JOIN = 1.2           # the syllables slide together into the joined word


def okuma_items() -> List[Dict]:
    """Lesson 4: reading words. The printed Elif-Ba's exercise page after the
    harakat: short words built from letters with harakat. Only words of exactly
    three fetha syllables are used — nothing not yet taught (no long vowels,
    tenvin or sukun). Each syllable is said with Diyanet's fetha recording for
    that letter, then the word with Diyanet's recording of the whole word."""
    import re

    fetha = _recordings(unit_fetha)
    uyg = unit_fetha()[1]
    folder = AUDIO / "elifba" / uyg["chapter"] / uyg["lesson"]
    items = []
    for row in uyg["groups"][0]["rows"]:
        for tile in row["tiles"]:
            word = tile["arabic"]
            if " " in word or word in UNSUITABLE_WORDS:
                continue
            clusters = re.findall(r"[ء-ي][ً-ْٰ]*", word)
            if len(clusters) != 3 or any(c[1:] != "َ" for c in clusters):
                continue
            letters = ["ا" if c[0] in "اأ" else c[0] for c in clusters]
            if not all(l in fetha for l in letters):
                continue
            items.append({"text": word, "letter": letters[0], "sound": folder / f"{tile['sound']}.mp3",
                          "syllables": [{"text": c, "sound": fetha[l][1]} for c, l in zip(clusters, letters)]})
    return items


def karisik_items() -> List[Dict]:
    """Ders 1b: every letter again, out of alphabet order. A fixed shuffle, so a
    re-render is the same video; no letter sits next to its alphabet neighbour,
    since a child who knows the order would otherwise just continue it."""
    import random

    letters = list(JE)
    rng = random.Random(1)
    while True:
        rng.shuffle(letters)
        if all(abs(JE.index(a) - JE.index(b)) > 1 for a, b in zip(letters, letters[1:])):
            break
    return [{"text": l, "letter": l, "sound": name_sound(l), "quiz": True} for l in letters]


def karisik_hareke_items() -> List[Dict]:
    """Ders 3b: every letter once more, each with one hareke, out of order: a
    quiz like ders 1b (the owner asked for it on 2026-11-29). The syllable waits
    in silence, then Diyanet's recording of it is heard. The harakat are spread
    evenly (10 fetha, 9 kesra, 9 damme) and never the same three in a row; no
    letter sits next to its alphabet neighbour. A fixed shuffle, so a re-render
    is the same video. Ya is written dotted, as in ders 3."""
    import random

    units = {"fetha": _recordings(unit_fetha), "kesra": _recordings(unit_kesra), "damme": _recordings(unit_damme)}
    rng = random.Random(3)
    letters = list(JE)
    while True:
        rng.shuffle(letters)
        if all(abs(JE.index(a) - JE.index(b)) > 1 for a, b in zip(letters, letters[1:])):
            break
    while True:
        marks = ["fetha"] * 10 + ["kesra"] * 9 + ["damme"] * 9
        rng.shuffle(marks)
        if all(len({a, b, c}) > 1 for a, b, c in zip(marks, marks[1:], marks[2:])):
            break
    items = []
    for letter, hareke in zip(letters, marks):
        text, sound = units[hareke][letter]
        if letter == "ى":
            text = "ي" + text[1:]
        items.append({"text": text, "letter": letter, "sound": sound, "hareke": hareke, "quiz": True,
                      "mark": HARAKAT_COLORS[hareke]})
    return items


#: Words in Diyanet's kesra and damme pages that a child should not chant, as in ders 4.
UNSUITABLE_WORDS_5 = {"فَفَزِعَ"}       # "and was terrified"


def harekeli_items() -> List[Dict]:
    """Ders 5: reading with all three harakat. First rows of three syllables, each
    letter of the alphabet in turn and every row holding a fetha, a kesra and a
    damme in a different order, read right to left; then the words Diyanet has
    whose syllables use only these three marks, with at least one kesra or damme
    (no long vowels or tenvin, which come later). Five words: a sixth, فَفَزِعَ,
    means "was terrified" and is left out."""
    import itertools
    import re

    units = {"fetha": _recordings(unit_fetha), "kesra": _recordings(unit_kesra), "damme": _recordings(unit_damme)}
    by_mark = {"َ": "fetha", "ِ": "kesra", "ُ": "damme"}
    orders = list(itertools.permutations(["fetha", "kesra", "damme"]))
    letters = list(JE) + list(JE[:2])                  # 28 letters: the last row wraps to ا ب
    items = []
    for r in range(0, 30, 3):
        row = letters[r:r + 3]
        forms = []
        for letter, hareke in zip(row, orders[(r // 3) % len(orders)]):
            text, sound = units[hareke][letter]
            if letter == "ى":
                text = "ي" + text[1:]
            if ARABIC_VOICE == "tts":
                from elifba.tts_syllables import syllable_file
                sound = syllable_file(letter, hareke)
            forms.append({"text": text, "sound": sound, "hareke": hareke})
        items.append({"text": " ".join(f["text"] for f in forms), "letter": row[0], "forms": forms})
    items[0]["chapter"] = "Heceler"

    words = []
    for unit in (unit_kesra, unit_damme):
        uyg = unit()[1]
        folder = AUDIO / "elifba" / uyg["chapter"] / uyg["lesson"]
        for group in uyg["groups"]:
            for row in group["rows"]:
                for tile in row["tiles"]:
                    word = tile["arabic"]
                    clusters = re.findall(r"[ء-ي][ً-ْٰ۪]*", word)
                    if " " in word or "".join(clusters) != word or word in UNSUITABLE_WORDS_5:
                        continue
                    if not all(len(c) == 2 and c[1] in by_mark for c in clusters):
                        continue
                    if not any(by_mark[c[1]] != "fetha" for c in clusters) or not 3 <= len(clusters) <= 4:
                        continue
                    syllables = []
                    for c in clusters:
                        hareke, letter = by_mark[c[1]], "ا" if c[0] in "اأ" else c[0]
                        syllables.append({"text": c, "sound": units[hareke][letter][1], "hareke": hareke})
                    marks = {h: HARAKAT_COLORS[h] for h in HARAKAT_COLORS if any(x["hareke"] == h for x in syllables)}
                    words.append({"text": word, "letter": clusters[0][0], "sound": folder / f"{tile['sound']}.mp3",
                                  "syllables": syllables, "mark": marks,
                                  # all three harakat, none above a tall stem: in وَطُبِعَ
                                  # the damme over ط reaches into the thumbnail's title
                                  "thumb": word == "وَوُضِعَ"})
    words.sort(key=lambda w: len(w["syllables"]))             # three syllables first, then four
    if ARABIC_VOICE == "tts":
        # the paper lesson: as many words as fit after the rows, written and said like ders 3's
        from elifba.tts_arabic import readable, whole_word
        kept = []
        for w in words:
            if w["text"] not in PAPER_WORDS_5:
                continue
            sound, said = whole_word(PAPER_WORDS_5.index(w["text"]) + 1, [readable(x) for x in PAPER_WORDS_5], "ders5_words")
            for row in items:
                row["pause"] = 1.8         # the rows give the words the seconds they need
            kept.append({"text": w["text"], "letter": w["letter"], "sound": sound, "said": said, "mark": w["mark"]})
        words = kept
    elif STYLE == "paper":
        # Diyanet's own recordings (owner, 2026-12-26: "many pronunciation errors" in the TTS).
        # They are slow and clear, 2 s a word, so two words fit; together they hold all three harakat
        for row in items:
            row["pause"] = HUMAN_ROW_PAUSE
        words = [{"text": w["text"], "letter": w["letter"], "sound": w["sound"], "said": human_onsets(w["text"]),
                  "mark": w["mark"]} for w in words if w["text"] in HUMAN_WORDS_5]
    words[0]["chapter"] = "Kelimeler"
    return items + words


#: ders 5's words in the paper style: ten rows leave time for three; between them they hold
#: all three harakat (their stroke order is in engine.js, STROKES)
PAPER_WORDS_5 = ["اَمِنَ", "سُبُلَ", "وَطُبِعَ"]


HUMAN_WORDS_5, HUMAN_ROW_PAUSE = PAPER_WORDS_5[:2], 1.2


#: Words voice B does not say clearly (Whisper, 2026-12-19: نَبَذَ heard as "لذيذة", تَرَكَ as
#: "تيروكي", ثَمَرَ lost its th): ders 3 takes the next words instead.
UNCLEAR_IN_VOICE_B = {"نَبَذَ", "تَرَكَ", "ثَمَرَ"}


def yazilis_items() -> List[Dict]:
    """Paper ders 3 (owner, 2026-12-19: "gewoon de schrijfvolgorde, simpele woorden"):
    the brush writes a short word as a hand would, right to left, the body first,
    then its dots, then the harakat; then the word is said, a pause, said again.
    The words are ders 4's (three fetha syllables, Diyanet's recordings), once each."""
    seen, items = set(), []
    for w in okuma_items():
        if w["text"] in seen or w["text"] in UNCLEAR_IN_VOICE_B:
            continue
        seen.add(w["text"])
        sound = w["sound"]
        said = None
        if ARABIC_VOICE == "tts":
            from elifba.tts_arabic import word_file, word_onsets
            sound = word_file(w["text"])
            if sound is None:              # only the words that fit the lesson were voiced
                break
            said = word_onsets(w["text"])  # syllable by syllable: the brush points at each
        elif w["text"] in WORD_ONSETS:
            said = human_onsets(w["text"])
        else:                              # only the words whose strokes and timing are known
            break
        items.append({"text": w["text"], "letter": w["letter"], "sound": sound,
                      "mark": HARAKAT_COLORS["fetha"], **({"said": said} if said else {})})
    return items


#: The numbers videos (owner, 2026-12-19): 1 to 20 in Dutch, Turkish and English, in the
#: paper style and voice B. Human recordings from Wikimedia Commons (fetch_numbers.py),
#: credited per file in data/numbers_sources.json.
NUMBER_LESSONS = {
    "getallen": {"language": "nl", "heading": "Getallen", "subtitle": "1 tot 20", "cheer": "Goed zo!"},
    "sayilar": {"language": "tr", "heading": "Sayılar", "subtitle": "1'den 20'ye", "cheer": "Aferin!"},
    "numbers": {"language": "en", "heading": "Numbers", "subtitle": "1 to 20", "cheer": "Well done!"},
}


#: whose voice says the numbers: "tts" (ElevenLabs text-to-speech in voice B's voice,
#: tts_eleven.py; what --voice b uses), "google" (tts_google.py) or "human" (the Commons
#: recordings, rejected by the owner on 2026-12-19). render.py sets it.
NUMBER_VOICE = "human"
NUMBER_FOLDER = {"human": "numbers", "tts": "numbers_tts", "google": "numbers_google"}


def number_items(lang: str) -> List[Dict]:
    """1 to 20: the numeral, then one dot per unit in a ten-frame; from 11 on the first
    ten-frame arrives full and only the units are dotted."""
    folder = AUDIO / NUMBER_FOLDER[NUMBER_VOICE] / lang
    items = []
    for n in range(1, 21):
        sound = next(folder.glob(f"{n}.*"), folder / f"{n}.wav")
        items.append({"text": str(n), "count": n, "pre": 10 if n > 10 else 0, "sound": sound,
                      "color": PALETTE[(n - 1) % len(PALETTE)]})
    return items


#: after a number's second hearing: shorter than a letter's, so 1 to 20 fits in five minutes
NUMBER_AFTER = 0.4


def number_segment(s: Script, item: Dict, number: int) -> None:
    """The numeral is painted, its dots dabbed; then it is said, a pause, said again."""
    scene = s.open_scene("letter", text=item["text"], color=item["color"], rim=item["color"], mark=None,
                         heavy=False, number=number, count=item["count"], pre=item["pre"])
    natural = paint_seconds(item["text"])
    scene["paint"] = [round(s.t + BRUSH_LEAD, 3), round(s.t + BRUSH_LEAD + natural, 3)]
    s.wait(BRUSH_LEAD + paint_until_last(item["text"]) + SETTLE)
    s.play(item["sound"], target="letter")
    s.wait(SANDWICH_PAUSE)
    s.play(item["sound"], target="letter")
    s.wait(NUMBER_AFTER)
    s.close_scene(scene)


#: number, items, subtitle on the title card, whether the cards show a coloured hareke
LESSONS = {
    "harfler": (1, harfler_items, "Harfler", False),
    "kelime": (2, lambda: kelime_items(0), "Harfler ve Kelimeler", False),
    "harekeler": (3, harekeler_items, "Harekeler", True),
    "okuma": (4, okuma_items, "Kelime Okuyalım", True),
    "karisik": ("1b", karisik_items, "Bu Harf Hangisi?", False),
    "karisik_hareke": ("3b", karisik_hareke_items, "Karışık Harekeler", True),
    "harekeli": (5, harekeli_items, "Harekelerle Okuyalım", True),
    "fetha": (2, fetha_items, "Fetha", True),
    # the paper series (owner, 2026-12-19): ders 1 and 2 in two parts each, ders 3 words
    "harfler_1": ("1", lambda: harfler_items()[:14], "Harfler 1", False),
    "harfler_2": ("1", lambda: harfler_items()[14:], "Harfler 2", False),
    "karisik_1": ("2", lambda: karisik_items()[:14], "Karışık Harfler 1", False),
    "karisik_2": ("2", lambda: karisik_items()[14:], "Karışık Harfler 2", False),
    "yazilis": ("3", yazilis_items, "Kelime Yazalım", True),
    # ders 3 of the book in the paper style (owner, 2026-12-24: every ders with the brush)
    "harekeler_1": ("3", lambda: harekeler_items()[:14], "Harekeler 1", True),
    "harekeler_2": ("3", lambda: harekeler_items()[14:], "Harekeler 2", True),
    # the paper ders 3 with Diyanet's own recordings: they are longer, so three parts, not two
    "harekeler_p1": ("3", lambda: harekeler_items()[:10], "Harekeler 1", True),
    "harekeler_p2": ("3", lambda: harekeler_items()[10:19], "Harekeler 2", True),
    "harekeler_p3": ("3", lambda: harekeler_items()[19:], "Harekeler 3", True),
    **{k: ("", (lambda lang=v["language"]: number_items(lang)), v["subtitle"], False) for k, v in NUMBER_LESSONS.items()},
}


def words_segment(s: Script, item: Dict, number: int) -> None:
    """A letter, named; then the three words it appears in, each spelled by Diyanet."""
    letter = item["letter"]
    scene = s.open_scene("words", letter=letter, words=[w["text"] for w in item["words"]], color=INK,
                         rim=color_of(letter), heavy=letter in HEAVY, number=number)
    s.wait(APPEAR)
    s.play(item["sound"], target="iso")
    s.wait(1.0)
    spell = []
    for k, w in enumerate(item["words"]):
        start = s.play(w["sound"], target=f"word:{k}")
        # when each letter of the word is said, so the screen can light it as it is read
        spell.append([[round(start + a, 3), round(start + b, 3)] for a, b in SPELLING[w["sound"].name]])
        s.wait(WORD_GAP)
    scene["spell"] = spell
    s.wait(0.3)
    s.close_scene(scene)


def build_length(item: Dict) -> float:
    """How long build_segment will take for ``item``."""
    syl = sum(duration(x["sound"]) + SYLLABLE_GAP for x in item["syllables"])
    return APPEAR + syl + JOIN + HEARINGS * (duration(item["sound"]) + PAUSE)


def fit_items(items: List[Dict], budget: float) -> List[Dict]:
    """The longest prefix of ``items`` whose segments fit in ``budget`` seconds."""
    out, used = [], 0.0
    for it in items:
        need = build_length(it) if "syllables" in it else 0.0
        if used + need > budget:
            break
        out.append(it)
        used += need
    return out


def build_segment(s: Script, item: Dict, number: int) -> None:
    """Three syllables, each said as it lights up; they slide together into the
    word; the word is read, a pause, read again."""
    scene = s.open_scene("build", word=item["text"], syllables=[x["text"] for x in item["syllables"]],
                         color=INK, rim=color_of(item["letter"]), mark=item.get("mark", HARAKAT_COLORS["fetha"]),
                         number=number)
    s.wait(APPEAR)
    for k, syl in enumerate(item["syllables"]):
        s.play(syl["sound"], target=f"syl:{k}")
        s.wait(SYLLABLE_GAP)
    join = s.t
    s.beats.append({"t": round(join, 3), "dur": JOIN, "target": "join"})
    s.wait(JOIN)
    for _ in range(HEARINGS):
        s.play(item["sound"], target="word")
        s.wait(PAUSE)
    s.close_scene(scene)


def triple_segment(s: Script, item: Dict, number: int) -> None:
    """One letter with its three harakat: each said in turn, right to left, a pause after each."""
    letter = item["letter"]
    forms = [{"text": f["text"], "mark": HARAKAT_COLORS[f["hareke"]]} for f in item["forms"]]
    scene = s.open_scene("triple", forms=forms, color=INK, rim=color_of(letter),
                         heavy=letter in HEAVY, number=number)
    s.wait(APPEAR)
    for k, f in enumerate(item["forms"]):
        s.play(f["sound"], target=f"form:{k}")
        s.wait(TRIPLE_GAP)
    s.wait(0.4)
    s.close_scene(scene)


#: the paper ders 3 (2026-12-24): after a hareke's last stroke, before it is said; after the
#: third, before all three are said again; between those three; after them
FORM_SAID, FORMS_PAUSE, FORMS_GAP, FORMS_AFTER = 0.12, 2.2, 0.5, 0.9


def forms_key(item: Dict) -> str:
    """How a sheet of three forms is called in paint_times.json."""
    return " ".join(f["text"] for f in item["forms"])


def paper_triple_segment(s: Script, item: Dict, number: int) -> None:
    """Three letters already in ink; the brush paints each one's hareke, right to left, and
    it is said as its stroke ends (rinsing and dipping for the next colour is the pause);
    then all three again, the brush pointing at each."""
    key = forms_key(item)
    v = PAINT_TIMES.get(key, {"total": 13.0, "ends": [3.0, 7.3, 11.6]})
    scene = s.open_scene("triple", text=key, forms=[{"text": f["text"], "mark": HARAKAT_COLORS[f["hareke"]]} for f in item["forms"]],
                         color=INK, rim=color_of(item["letter"]), heavy=False, number=number)
    t0 = s.t + BRUSH_LEAD
    scene["paint"] = [round(t0, 3), round(t0 + v["total"], 3)]
    for k, f in enumerate(item["forms"]):
        s.t = max(s.t, t0 + v["ends"][k] + FORM_SAID)
        s.play(f["sound"], target=f"form:{k}")
    s.wait(item.get("pause", FORMS_PAUSE))
    for k, f in enumerate(item["forms"]):
        s.play(f["sound"], target=f"form:{k}")
        s.wait(FORMS_GAP if k < 2 else FORMS_AFTER)
    s.close_scene(scene)


#: the paper ders 2 (2026-12-24): after the letter's name; from a painted letter to the first
#: name of its word; between the names; after a word
NAME_AFTER, SPELL_LEAD, SPELL_GAP, WORD_AFTER = 0.35, 0.55, 0.16, 0.35


def spelled_names(word: str) -> list:
    """The recordings of a word's letters, by name (the ا ب ت of ders 1)."""
    plain = {"أ": "ا", "إ": "ا", "آ": "ا", "ي": "ى", "ه": "هـ", "ة": "ت"}
    out = []
    for ch in word:
        if ch in "{} ":
            continue
        out.append(name_sound(ch if ch in JE else plain[ch]))
    return out


def paper_words_segment(s: Script, item: Dict, number: int) -> None:
    """A letter painted and named; then its three words, in ink but for this letter: the
    brush paints it in, then points at each letter of the word as it is named."""
    letter = item["letter"]
    words = [w["text"].split(" ")[0] for w in item["words"]]      # "سكت جنة": the first word shows it
    key = f"kelime {letter}"
    groups = PAINT_TIMES.get(key, {"groups": [4.5, 2.0, 2.0, 2.0]})["groups"]
    scene = s.open_scene("words", text=key, letter=letter, words=words, color=INK, rim=color_of(letter),
                         heavy=letter in HEAVY, number=number)
    s.wait(BRUSH_LEAD)
    segs, spell = [round(s.t, 3)], []
    s.wait(groups[0] + 0.1)
    s.play(item["sound"], target="iso")
    s.wait(NAME_AFTER)
    for k, w in enumerate(words):
        segs.append(round(s.t, 3))
        s.wait(groups[k + 1] + SPELL_LEAD)
        said = []
        for i, sound in enumerate(spelled_names(w)):
            if i:
                s.wait(SPELL_GAP)
            start = s.play(sound, target=f"word:{k}")
            said.append([round(start, 3), round(s.t, 3)])
        spell.append(said)
        s.wait(WORD_AFTER)
    scene["segs"], scene["spell"] = segs, spell
    s.wait(0.5)
    s.close_scene(scene)


def letter_segment(s: Script, item: Dict, number: int, marked: bool, paper: bool = False) -> None:
    letter = item["letter"]
    scene = s.open_scene("letter", text=item["text"], color=INK if marked else color_of(letter),
                         rim=color_of(letter), mark=item.get("mark", MARK_COLOR) if marked else None,
                         heavy=letter in HEAVY, number=number)
    if paper and item.get("said"):
        scene["said"] = item["said"]       # when each syllable starts in a hearing
    if paper:
        natural = paint_seconds(item["text"])
        scene["paint"] = [round(s.t + BRUSH_LEAD, 3), round(s.t + BRUSH_LEAD + natural, 3)]
        s.wait(BRUSH_LEAD + paint_until_last(item["text"]) + SETTLE)     # finished: it is said
    else:
        s.wait(APPEAR)
    if paper:                          # ta ... pause ... ta, then the next letter
        s.play(item["sound"], target="letter")
        s.wait(SANDWICH_PAUSE)
        s.play(item["sound"], target="letter")
        s.wait(AFTER_SECOND)
    elif item.get("quiz"):
        s.wait(GUESS)                  # the child names it first
        s.play(item["sound"], target="letter")
        s.wait(PAUSE)
    else:
        for _ in range(HEARINGS):
            s.play(item["sound"], target="letter")
            s.wait(PAUSE)
    s.close_scene(scene)


def _thumb_word(items: List[Dict]) -> Optional[Dict]:
    """The word the thumbnail builds from its syllables: ders 4's fourth (بَعَثَ),
    or the first that shows all three harakat."""
    words = [it for it in items if "syllables" in it]
    if not words:
        return None
    pick = next((w for w in words if w.get("thumb")), words[min(3, len(words) - 1)])
    return {"word": pick["text"], "syllables": [x["text"] for x in pick["syllables"]], "mark": pick.get("mark")}


def paper_letter_length(item: Dict) -> float:
    """How long a letter takes in the paper style: painted, said, pause, said again."""
    return (BRUSH_LEAD + paint_until_last(item["text"]) + SETTLE + 2 * duration(item["sound"])
            + SANDWICH_PAUSE + AFTER_SECOND)


def episode(lesson: str = "harfler", style: str = "garden", fit: bool = True) -> Dict:
    global STYLE
    STYLE = style
    number, make, subtitle, marked = LESSONS[lesson]
    paper = style == "paper"
    items = make()
    numbers = NUMBER_LESSONS.get(lesson)
    if paper and fit and items and not numbers and not any(k in items[0] for k in ("syllables", "forms", "words")):
        # slow writing takes time: as many letters as fit in the lesson's limit
        # the besmele, title and "Aferin!" sheets arrive painted (engine: PREPAINTED)
        budget = LESSON_MAX_SECONDS.get(lesson, MAX_SECONDS) - (0.6 + duration(BESMELE) + 1.0) - 3.4 - 6.5 - 1.0
        # keep the harakat balanced and no alphabet neighbours side by side
        quiz = bool(items[0].get("quiz"))
        kept, used, pool = [], 0.0, list(items)
        while pool:
            counts = {h: sum(k.get("hareke") == h for k in kept) for h in ("fetha", "kesra", "damme")}
            def fits(it):
                if quiz and kept and abs(JE.index(kept[-1]["letter"]) - JE.index(it["letter"])) <= 1:
                    return False
                return "hareke" not in it or counts[it["hareke"]] <= min(counts.values())
            nxt = next((it for it in pool if fits(it)), None)
            if nxt is None:
                break
            need = paper_letter_length(nxt)
            if used + need > budget:
                pool.remove(nxt)
                continue
            kept.append(nxt)
            pool.remove(nxt)
            used += need
        items = kept
    if items and "syllables" in items[0]:
        # as many words as fit: besmele (~8.6 s), title (3.4 s) and outro (6.5 s) take the rest
        items = fit_items(items, LESSON_MAX_SECONDS.get(lesson, MAX_SECONDS) - 8.6 - 3.4 - 6.5 - 1.0)
    s = Script()

    scene = s.open_scene("besmele")
    s.chapters.append({"t": 0.0, "title": "Besmele"})     # YouTube wants the first chapter at 0:00
    s.wait(0.6)
    said = s.t
    s.play(BESMELE, target="besmele", kind="quran")
    s.wait(1.0)
    s.close_scene(scene)

    scene = s.open_scene("title", subtitle=subtitle, **({"heading": numbers["heading"]} if numbers else {}))
    s.wait(3.4)
    s.close_scene(scene)

    named = any("chapter" in it for it in items)
    for i, item in enumerate(items):
        if named:
            if "chapter" in item:
                s.chapters.append({"t": round(s.t, 3), "title": item["chapter"]})
        elif i % (5 if numbers else CHAPTER_EVERY) == 0:
            last = items[min(i + (5 if numbers else CHAPTER_EVERY), len(items)) - 1]
            s.chapters.append({"t": round(s.t, 3), "title": f"{item['text']} – {last['text']}"})
        if numbers:
            number_segment(s, item, i)
        elif "syllables" in item:
            build_segment(s, item, i)
        elif "words" in item:
            (paper_words_segment if paper else words_segment)(s, item, i)
        elif "forms" in item:
            (paper_triple_segment if paper else triple_segment)(s, item, i)
        else:
            letter_segment(s, item, i, marked, paper)

    # the closing five seconds stay inside the last chapter: YouTube wants 10 s or more each
    scene = s.open_scene("outro", texts=[it["text"] for it in items],
                         colors=[it["color"] if numbers else INK if marked else color_of(it["letter"]) for it in items],
                         rims=[it["color"] if numbers else color_of(it["letter"]) for it in items],
                         mark=MARK_COLOR if marked and "forms" not in items[0] else None,
                         triples=[[{"text": f["text"], "mark": HARAKAT_COLORS[f["hareke"]]} for f in it["forms"]]
                                  for it in items[:4]] if "forms" in items[0] else None,
                         # a lesson whose cards each carry their own hareke shows three on the thumbnail
                         picks=[{"text": it["text"], "mark": it["mark"]} for it in items[:3]]
                         if "hareke" in items[0] else None,
                         build=_thumb_word(items))
    if numbers:
        scene["cheer"] = numbers["cheer"]
    s.wait(6.5)                # night falls, lanterns rise, "Aferin!"
    s.close_scene(scene)

    # a thumbnail name short enough for one line, and (for the words lesson) an example row
    thumb_heading = subtitle.replace("Harfler ve Kelimeler", "Kelimeler")
    if "words" in items[0]:
        ex = items[1] if len(items) > 1 else items[0]          # ب, ز or ق: a clear, dotted letter
        scene["example"] = {"letter": ex["letter"], "words": [w["text"] for w in ex["words"]],
                            "rim": color_of(ex["letter"]), "color": INK}
    return {"lesson": lesson, "number": number, "subtitle": subtitle, "thumb_heading": thumb_heading, "style": style,
            "language": numbers["language"] if numbers else "ar",
            "max_seconds": LESSON_MAX_SECONDS.get(lesson, MAX_SECONDS),
            "items": [it["text"] for it in items],
            "duration": round(s.t, 3), "scenes": s.scenes, "audio": s.audio, "beats": s.beats,
            "chapters": s.chapters}


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    ep = episode(sys.argv[1] if len(sys.argv) > 1 else "harfler")
    print(json.dumps({k: ep[k] for k in ("lesson", "duration", "chapters")}, ensure_ascii=False))
