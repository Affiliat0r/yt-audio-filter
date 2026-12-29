"""Elif-Ba: the curriculum port and the toddler storyboard.

The sound numbering is the part that can silently go wrong: one slipped index and
every tile after it plays the next letter's recording. These pin the helpers to
the numbering Diyanet's site uses.
"""

import json
from pathlib import Path

import pytest

from elifba import curriculum as c
from elifba.storyboard import HEARINGS, MAX_SECONDS, Script, episode

AUDIO = Path(c.__file__).resolve().parent / "audio"


def sounds(rows):
    return [[t["sound"] for t in r["tiles"]] for r in rows]


def test_fetha_thick_rows_skip_a_number_between_rows():
    # The fetha lesson's thick rows have kalinRowGap=1: btn_25-28, then btn_30-33.
    thin, thick = c.ye([c.fetha(x) for x in c.HE], [f"{x}َ" for x in c.BE], 1, 25, kalin_row_gap=1)
    assert sounds(thick["rows"]) == [["btn_25", "btn_26", "btn_27", "btn_28"], ["btn_30", "btn_31", "btn_32", "btn_33"]]
    assert sounds(thin["rows"])[0] == ["btn_1", "btn_2", "btn_3", "btn_4", "btn_5"]


def test_the_last_thin_row_takes_the_remainder():
    thin, _ = c.ye(c.EE, c.KE, 1, 22)
    assert [len(r["tiles"]) for r in thin["rows"]] == [5, 5, 5, 6]
    assert thin["rows"][-1]["tiles"][-1]["sound"] == "btn_21"


def test_rhythm_rows_are_numbered_across_both_groups():
    thin, thick = c.ye(c.HE, c.BE, 1, 21)
    assert [r["ritmikSound"] for r in thin["rows"] + thick["rows"]] == [f"satir_{i}" for i in range(1, 7)]


def test_letter_and_its_name_share_one_recording():
    rows = c.be_pairs(6, [["ح", "حا"], ["خ", "خا"]])
    assert sounds(rows) == [["btn_6", "btn_7"], ["btn_6", "btn_7"]]


def test_comparison_sets_give_one_recording_per_letter_across_forms():
    rows = c.sets([["بَ", "تَ"], ["بَا", "تَا"], ["بًا", "تًا"]], 1, 5)
    assert sounds(rows) == [["btn_1", "btn_2"]] * 3


def test_names_of_all_28_letters_are_in_alphabet_order():
    unit = c.build()[0]
    harfler = unit["lessons"][0]
    tiles = [t for r in harfler["groups"][0]["rows"] for t in r["tiles"]]
    assert [t["arabic"] for t in tiles] == c.JE
    assert [t["sound"] for t in tiles] == [f"btn_{i}" for i in range(1, 29)]


@pytest.mark.skipif(not AUDIO.exists(), reason="run python -m elifba.fetch_audio first")
def test_every_referenced_recording_is_on_disk_or_known_missing():
    missing = set(json.loads((AUDIO / "missing.json").read_text()))
    absent = []
    for unit in c.build():
        for les in unit["lessons"]:
            for name in c.iter_sounds(les):
                rel = c.sound_path(les, name)
                if rel not in missing and not (AUDIO / rel).exists():
                    absent.append(rel)
    assert absent == []


NEEDS_AUDIO = pytest.mark.skipif(not (AUDIO / "quran").exists(), reason="run python -m elifba.fetch_audio first")


@NEEDS_AUDIO
def test_no_two_sounds_overlap_and_scenes_tile_the_video():
    ep = episode()
    spans = sorted((a["t"], a["t"] + a["dur"]) for a in ep["audio"])
    for (a0, a1), (b0, _) in zip(spans, spans[1:]):
        assert b0 >= a1 - 1e-3, "two sounds overlap"
    for prev, nxt in zip(ep["scenes"], ep["scenes"][1:]):
        assert abs(prev["end"] - nxt["start"]) < 1e-3
    assert ep["scenes"][-1]["end"] == pytest.approx(ep["duration"], abs=1e-3)


@NEEDS_AUDIO
def test_all_28_letters_in_order_each_named_twice_within_five_minutes():
    ep = episode()
    letters = [s["text"] for s in ep["scenes"] if s["type"] == "letter"]
    assert letters == c.JE
    names = [a["path"] for a in ep["audio"] if "harfler/harfler" in a["path"]]
    assert names == [f"audio/elifba/harfler/harfler/btn_{i}.mp3" for i in range(1, 29) for _ in range(HEARINGS)]
    assert ep["duration"] <= MAX_SECONDS


@NEEDS_AUDIO
def test_youtube_chapters_are_at_least_ten_seconds_apart():
    ep = episode()
    ts = [ch["t"] for ch in ep["chapters"]] + [ep["duration"]]
    assert ts[0] == 0
    assert all(b - a >= 10 for a, b in zip(ts, ts[1:]))


@NEEDS_AUDIO
def test_fetha_lesson_is_thin_letters_then_thick_with_the_books_ya():
    ep = episode("fetha")
    assert len(ep["items"]) == 28
    assert ep["items"][:3] == ["اَ", "بَ", "تَ"]
    assert ep["items"][20:] == ["خَ", "رَ", "غَ", "قَ", "صَ", "ضَ", "طَ", "ظَ"]
    assert "يَ" in ep["items"] and "ىَ" not in ep["items"]   # the printed Elif-Ba's spelling
    sounds = [a["path"].split("/")[-1] for a in ep["audio"] if "fetha/fetha" in a["path"]][::2]
    assert sounds[19:22] == ["btn_20.mp3", "btn_25.mp3", "btn_26.mp3"]   # Diyanet's numbering skips 21-24
    assert ep["duration"] <= MAX_SECONDS


@NEEDS_AUDIO
def test_harekeler_gives_every_letter_fetha_kesra_damme_from_their_own_units():
    ep = episode("harekeler")
    triples = [s for s in ep["scenes"] if s["type"] == "triple"]
    assert len(triples) == 28
    assert [f["text"] for f in triples[1]["forms"]] == ["بَ", "بِ", "بُ"]
    assert [f["text"] for f in triples[27]["forms"]] == ["يَ", "يِ", "يُ"]   # the book's dotted ya
    paths = [a["path"] for a in ep["audio"] if "/elifba/" in a["path"] and "harfler" not in a["path"]]
    assert len(paths) == 84
    assert paths[3:6] == ["audio/elifba/fetha/fetha/btn_2.mp3", "audio/elifba/kesra/kesra/btn_2.mp3",
                          "audio/elifba/damme/damme/btn_2.mp3"]
    # ra is thick with fetha and damme but thin with kesra in Diyanet's units: three different slots
    ra = paths[9 * 3:9 * 3 + 3]
    assert ra == ["audio/elifba/fetha/fetha/btn_26.mp3", "audio/elifba/kesra/kesra/btn_9.mp3",
                  "audio/elifba/damme/damme/btn_22.mp3"]
    assert ep["duration"] <= MAX_SECONDS


@NEEDS_AUDIO
def test_letters_in_words_is_one_video_with_all_28_letters():
    ep = episode("kelime")
    scenes = [s for s in ep["scenes"] if s["type"] == "words"]
    assert [s["letter"] for s in scenes] == c.JE
    assert all(len(s["words"]) == 3 for s in scenes)
    assert ep["duration"] <= ep["max_seconds"]
    ba = next(s for s in scenes if s["letter"] == "ب")
    assert ba["words"] == ["{ب}عث", "ع{ب}د", "وه{ب}"]          # start, middle, end
    words = [a["path"] for a in ep["audio"] if "sekilleri" in a["path"]]
    assert words[3:6] == [f"audio/elifba/harfler/sekilleri/btn_{n}.mp3" for n in (12, 13, 14)]
    # the letter on its own is named with lesson 1's recording, so alif stays "Elif"
    assert ep["audio"][1]["path"] == "audio/elifba/harfler/harfler/btn_1.mp3"


def test_only_the_words_lesson_may_run_past_five_minutes():
    from elifba.storyboard import LESSON_MAX_SECONDS

    assert LESSON_MAX_SECONDS == {"kelime": 720}


def test_every_spelled_word_has_one_timing_per_letter_in_order():
    from elifba.spelling import letters_of
    from elifba.storyboard import SPELLING, kelime_items

    for item in kelime_items(0):
        for w in item["words"]:
            segs = SPELLING[w["sound"].name]
            assert len(segs) == len(letters_of(w["text"])), w["text"]
            assert all(a < b for a, b in segs)
            assert all(b1 <= a2 for (_, b1), (a2, _) in zip(segs, segs[1:]))


@NEEDS_AUDIO
def test_the_words_scene_carries_letter_timings_inside_each_word():
    ep = episode("kelime")
    ba = next(s for s in ep["scenes"] if s.get("letter") == "ب")
    word0 = next(a for a in ep["audio"] if a["path"].endswith("sekilleri/btn_12.mp3"))
    first, last = ba["spell"][0][0], ba["spell"][0][-1]
    assert word0["t"] <= first[0] and last[1] <= word0["t"] + word0["dur"] + 0.05


@NEEDS_AUDIO
def test_reading_lesson_builds_three_fetha_syllables_into_suitable_words():
    from elifba.storyboard import UNSUITABLE_WORDS

    ep = episode("okuma")
    scenes = [s for s in ep["scenes"] if s["type"] == "build"]
    assert len(scenes) >= 12
    for sc in scenes:
        assert len(sc["syllables"]) == 3 and all(x.endswith("َ") for x in sc["syllables"])
        assert sc["word"] not in UNSUITABLE_WORDS
    assert scenes[3]["word"] == "بَعَثَ" and scenes[3]["syllables"] == ["بَ", "عَ", "ثَ"]
    syl = [a["path"] for a in ep["audio"] if "/fetha/fetha/" in a["path"]]
    assert syl[9:12] == ["audio/elifba/fetha/fetha/btn_2.mp3", "audio/elifba/fetha/fetha/btn_12.mp3",
                         "audio/elifba/fetha/fetha/btn_4.mp3"]   # bâ, ayn, se: each letter's own fetha recording
    assert ep["duration"] <= MAX_SECONDS


def test_markless_font_lays_out_exactly_like_scheherazade():
    """The clay sprites paint the letters over coloured marks with this font.
    It must differ from Scheherazade only in blank mark outlines: any change to
    an advance or a positioning rule shifts the letters off their marks again
    (as stripping the marks from the string did to سَاَلَ)."""
    ttlib = pytest.importorskip("fontTools.ttLib")
    from elifba.markless_font import SOURCE, TARGET, mark_glyphs

    src, out = ttlib.TTFont(SOURCE), ttlib.TTFont(TARGET)
    blank = mark_glyphs(src)
    assert {src.getBestCmap()[cp] for cp in (0x064E, 0x0650, 0x064F, 0x0652, 0x0651)} <= blank
    assert not any(g.startswith(("uni0653", "uni0654")) for g in blank)      # maddah, hamza stay
    assert src["hmtx"].metrics == out["hmtx"].metrics
    assert src["GPOS"].compile(src) == out["GPOS"].compile(out)
    assert src["GSUB"].compile(src) == out["GSUB"].compile(out)
    for name in src.getGlyphOrder():
        if name in blank:
            assert out["glyf"][name].numberOfContours == 0, name
        else:
            assert out["glyf"][name].numberOfContours == src["glyf"][name].numberOfContours, name
    assert "Scheherazade" not in out["name"].getDebugName(1)             # OFL reserved name


def test_each_hareke_font_draws_only_its_own_mark_where_scheherazade_does():
    """Ders 5 colours fetha, kesra and damme apart with one font per hareke. Each
    must keep Scheherazade's layout and draw nothing but its own mark: a kept
    glyph built from parts once drew a fetha in the kesra font, and a pen that
    copied component references instead of outlines once drew nothing at all."""
    ttlib = pytest.importorskip("fontTools.ttLib")
    from elifba.markless_font import HAREKE_CODES, SOURCE, hareke_target

    src = ttlib.TTFont(SOURCE)
    cmap = src.getBestCmap()
    for hareke, code in HAREKE_CODES.items():
        out = ttlib.TTFont(hareke_target(hareke))
        assert src["hmtx"].metrics == out["hmtx"].metrics
        assert src["GPOS"].compile(src) == out["GPOS"].compile(out)
        drawn = {n for n in out.getGlyphOrder() if out["glyf"][n].numberOfContours != 0}
        assert cmap[int(code, 16)] in drawn, hareke
        assert all(code in n for n in drawn), (hareke, drawn)
        assert not any(out["glyf"][n].isComposite() for n in drawn)
        assert "Scheherazade" not in out["name"].getDebugName(1)


@NEEDS_AUDIO
def test_ders_1b_names_every_letter_once_out_of_order_after_a_silence():
    from elifba.storyboard import GUESS

    ep = episode("karisik")
    scenes = [s for s in ep["scenes"] if s["type"] == "letter"]
    letters = [s["text"] for s in scenes]
    assert sorted(letters) == sorted(c.JE) and letters != c.JE
    assert all(abs(c.JE.index(a) - c.JE.index(b)) > 1 for a, b in zip(letters, letters[1:]))
    for sc in scenes:
        said = [a for a in ep["audio"] if sc["start"] <= a["t"] < sc["end"]]
        assert len(said) == 1 and said[0]["t"] - sc["start"] >= GUESS        # the child goes first
    assert ep["duration"] <= MAX_SECONDS
    assert episode("karisik")["items"] == ep["items"]                      # the same shuffle every time


@NEEDS_AUDIO
def test_ders_3b_every_letter_once_with_one_hareke_shuffled_after_a_silence():
    from elifba.storyboard import GUESS, HARAKAT_COLORS, base_letter

    ep = episode("karisik_hareke")
    scenes = [s for s in ep["scenes"] if s["type"] == "letter"]
    letters = [base_letter(s["text"]).replace("ي", "ى") for s in scenes]
    assert sorted(letters) == sorted(c.JE) and letters != c.JE
    assert all(abs(c.JE.index(a) - c.JE.index(b)) > 1 for a, b in zip(letters, letters[1:]))
    marks = [s["mark"] for s in scenes]
    counts = sorted(marks.count(col) for col in HARAKAT_COLORS.values())
    assert counts == [9, 9, 10]                                              # harakat spread evenly
    assert all(len({a, b, c_}) > 1 for a, b, c_ in zip(marks, marks[1:], marks[2:]))
    for sc in scenes:
        said = [a for a in ep["audio"] if sc["start"] <= a["t"] < sc["end"]]
        assert len(said) == 1 and said[0]["t"] - sc["start"] >= GUESS        # the child goes first
    assert ep["duration"] <= MAX_SECONDS
    assert episode("karisik_hareke")["items"] == ep["items"]               # the same shuffle every time


@NEEDS_AUDIO
def test_paper_style_says_each_letter_pause_says_it_again_after_it_is_painted():
    # owner, 2026-12-13: "ta ... pause ... ta, then the next letter"; the letter is
    # finished before it is first said (the brush may go home during the first hearing)
    from elifba.storyboard import BRUSH_LEAD, SANDWICH_PAUSE, duration, paint_until_last

    ep = episode("karisik_hareke", style="paper")
    scenes = [s for s in ep["scenes"] if s["type"] == "letter"]
    assert len(scenes) >= 14 and ep["duration"] <= MAX_SECONDS
    for sc in scenes:
        said = [a for a in ep["audio"] if sc["start"] <= a["t"] < sc["end"]]
        assert len(said) == 2 and said[0]["path"] == said[1]["path"]
        assert said[0]["t"] >= sc["start"] + BRUSH_LEAD + paint_until_last(sc["text"])
        gap = said[1]["t"] - (said[0]["t"] + said[0]["dur"])
        assert abs(gap - SANDWICH_PAUSE) < 2e-3                          # times are kept to the ms
        assert sc["paint"][0] == pytest.approx(sc["start"] + BRUSH_LEAD, abs=1e-3)


@NEEDS_AUDIO
def test_ders_5_rows_mix_all_three_harakat_then_reads_words_from_the_right_units():
    ep = episode("harekeli")
    rows = [s for s in ep["scenes"] if s["type"] == "triple"]
    words = [s for s in ep["scenes"] if s["type"] == "build"]
    marks = {"#E4572E": "fetha", "#1C7CB8": "kesra", "#2A9D5B": "damme"}
    assert len(rows) == 10 and all({marks[f["mark"]] for f in r["forms"]} == set(marks.values()) for r in rows)
    assert [w["word"] for w in words] == ["اَمِنَ", "سُبُلَ", "فَطَفِقَ", "وَطُبِعَ", "وَوُضِعَ"]   # فَفَزِعَ left out
    sub = next(w for w in words if w["word"] == "سُبُلَ")
    said = [a["path"] for a in ep["audio"] if sub["start"] <= a["t"] < sub["end"]]
    assert "/damme/damme/" in said[0] and "/damme/damme/" in said[1] and "/fetha/fetha/" in said[2]
    assert sub["mark"] == {"fetha": "#E4572E", "damme": "#2A9D5B"}
    assert [c_["title"] for c_ in ep["chapters"]] == ["Besmele", "Heceler", "Kelimeler"]
    assert ep["duration"] <= MAX_SECONDS


def test_script_cursor_advances_past_waits():
    s = Script()
    s.wait(1.5)
    assert s.t == 1.5


def test_every_painted_letter_and_word_has_a_written_stroke_order(monkeypatch):
    """The brush writes in the order real hands do (STROKES in engine.js, read off
    handwriting videos): a geometric rule got ج, ص, ط and every joined word wrong."""
    import re
    from elifba import storyboard
    js = (Path(__file__).parent.parent / "elifba" / "engine" / "engine.js").read_text(encoding="utf-8")
    block = js[js.index("const STROKES = {"):js.index("const strokeKey")]
    keys = set(re.findall(r'^\s+"([^"]+)": \[', block, re.M))
    monkeypatch.setattr(storyboard, "ARABIC_VOICE", "tts")
    texts = set()
    for lesson in ("harfler_1", "harfler_2", "karisik_1", "karisik_2", "yazilis"):
        texts |= {re.sub("[\u064B-\u0652\u0670]", "", sc["text"])
                  for sc in episode(lesson, style="paper")["scenes"] if sc["type"] == "letter"}
    assert len(texts) >= 28 + 10          # every letter, and the words that fit in five minutes
    assert texts <= keys, sorted(texts - keys)


NEEDS_TTS = pytest.mark.skipif(not (AUDIO / "arabic_tts" / "takes" / "syllables2.mp3").exists(),
                               reason="the spoken syllables (elifba.tts_syllables) are not on this machine")


@NEEDS_TTS
def test_brush_ders_3_says_each_hareke_as_it_is_painted_then_all_three_again(monkeypatch):
    from elifba import storyboard
    monkeypatch.setattr(storyboard, "ARABIC_VOICE", "tts")
    letters = []
    for lesson in ("harekeler_1", "harekeler_2"):
        ep = episode(lesson, style="paper")
        assert ep["duration"] <= MAX_SECONDS
        for sc in (x for x in ep["scenes"] if x["type"] == "triple"):
            said = [a for a in ep["audio"] if sc["start"] <= a["t"] < sc["end"]]
            assert [a["path"] for a in said[:3]] == [a["path"] for a in said[3:]] and len(said) == 6
            ends = storyboard.PAINT_TIMES[sc["text"]]["ends"]
            assert all(a["t"] >= sc["paint"][0] + e for a, e in zip(said, ends))      # painted first, then said
            letters.append(said[0]["path"])
    assert len(set(letters)) == 28


@NEEDS_TTS
def test_brush_ders_2_names_every_letter_of_a_word_after_the_letter_is_painted_in(monkeypatch):
    from elifba import storyboard
    monkeypatch.setattr(storyboard, "ARABIC_VOICE", "tts")
    ep = episode("kelime", style="paper")
    assert ep["duration"] <= storyboard.LESSON_MAX_SECONDS["kelime"]
    scenes = [x for x in ep["scenes"] if x["type"] == "words"]
    assert len(scenes) == 28
    for sc in scenes:
        groups = storyboard.PAINT_TIMES[sc["text"]]["groups"]
        for k, (word, said) in enumerate(zip(sc["words"], sc["spell"])):
            assert len(said) == len(word.strip().replace("{", "").replace("}", ""))
            assert said[0][0] >= sc["segs"][k + 1] + groups[k + 1]


@NEEDS_TTS
def test_brush_ders_5_words_have_a_stroke_order_and_the_lesson_fits(monkeypatch):
    from elifba import storyboard
    monkeypatch.setattr(storyboard, "ARABIC_VOICE", "tts")
    ep = episode("harekeli", style="paper")
    words = [x for x in ep["scenes"] if x["type"] == "letter"]
    js = (Path(__file__).parent.parent / "elifba" / "engine" / "engine.js").read_text(encoding="utf-8")
    assert [w["text"] for w in words] == storyboard.PAPER_WORDS_5 and ep["duration"] <= MAX_SECONDS
    for w in words:
        bare = "".join(ch for ch in w["text"] if not "\u064b" <= ch <= "\u0652")
        assert js.count(f'"{bare}": [') == 2, bare                  # STROKES and POINTS


@NEEDS_AUDIO
@pytest.mark.parametrize("lesson", ["yazilis", "harekeli"])
def test_paper_ders_4_and_5_are_said_by_diyanet_and_the_brush_follows(lesson):
    """The TTS said "masala" for مَثَلَ and "la" for لُ (owner, 2026-12-26: "many pronunciation
    errors"): these lessons play the human recordings, untouched."""
    from elifba import storyboard
    ep = episode(lesson, style="paper")
    assert ep["duration"] <= MAX_SECONDS
    assert all(a["path"].startswith(("audio/elifba/", "audio/quran/")) for a in ep["audio"])
    words = [x for x in ep["scenes"] if x["type"] == "letter"]
    assert len(words) == (10 if lesson == "yazilis" else 2)
    js = (Path(__file__).parent.parent / "elifba" / "engine" / "engine.js").read_text(encoding="utf-8")
    for w in words:
        bare = "".join(ch for ch in w["text"] if not "\u064b" <= ch <= "\u0652")
        said = [a for a in ep["audio"] if w["start"] <= a["t"] < w["end"]]
        assert js.count(f'"{bare}": [') == 2, bare
        assert len(w["said"]) == len(bare) and w["said"] == sorted(w["said"])
        assert len(said) == 2 and w["said"][-1] < said[0]["dur"] - 0.2


@NEEDS_AUDIO
def test_paper_ders_3_in_three_parts_has_every_letter_in_the_human_voice():
    sounds = []
    for lesson in ("harekeler_p1", "harekeler_p2", "harekeler_p3"):
        ep = episode(lesson, style="paper")
        assert ep["duration"] <= MAX_SECONDS
        assert all(a["path"].startswith(("audio/elifba/", "audio/quran/")) for a in ep["audio"])
        sounds += [a["path"] for a in ep["audio"] if a["kind"] == "voice"]
    assert len(sounds) == 28 * 6 and len(set(sounds)) == 28 * 3


def test_every_numeral_is_written_from_its_top():
    """Traced by geometry, 9 was written from its tail upwards and 3's lower half appeared
    without the brush."""
    import re
    js = (Path(__file__).parent.parent / "elifba" / "engine" / "engine.js").read_text(encoding="utf-8")
    block = js[js.index("const DIGITS = {"):]
    block = block[:block.index("  };")]
    starts = re.findall(r"^    (\d): \[\[\[([\d.]+), ([\d.]+)\]", block, re.M)
    assert [d for d, _, _ in starts] == list("0123456789") and all(float(y) <= 2 for _, _, y in starts)


def test_the_numbers_are_a_series_of_their_own():
    """"The numbers mp4 are not Elif-Ba related" (owner, 2026-12-24)."""
    from elifba.render import output_base
    for lesson, name in (("getallen", "numbers_nl"), ("numbers", "numbers_en"), ("sayilar", "numbers_tr")):
        base = output_base(lesson, "paper", "b")
        assert (base.parent.name, base.name) == ("numbers", name)
    assert output_base("harfler_1", "paper", "b").name == "elifba_harfler_1_paper_voiceb"
    assert output_base("okuma", "garden", "diyanet").name == "elifba_okuma"


@pytest.mark.parametrize("lesson", ["getallen", "numbers", "sayilar"])
def test_title_and_closing_word_stay_inside_the_sheet(lesson):
    """"Well done!" ran over both edges of the paper; "Aferin!", for which the size was set, did not."""
    from elifba.render import open_page
    try:
        pw, browser, page = open_page(episode(lesson, style="paper"))
    except Exception as e:                          # no recordings, or no Edge / Playwright here
        pytest.skip(f"cannot open the lesson: {e}")
    try:
        lines = page.evaluate("window.__lines()")
    finally:
        browser.close()
        pw.stop()
    assert {q["type"] for q in lines} == {"besmele", "title", "outro"}
    assert all(q["share"] < 0.9 for q in lines), lines


@NEEDS_TTS
@pytest.mark.parametrize("lesson", ["kelime", "harekeler_1", "harekeli", "yazilis"])
def test_no_dot_or_part_of_a_letter_is_left_unpainted(monkeypatch, lesson):
    """ن's dot in نظر was never painted: another letter. Every connected part of every glyph
    must be covered once its sheet is finished."""
    from elifba import storyboard
    from elifba.render import open_page
    monkeypatch.setattr(storyboard, "ARABIC_VOICE", "tts")
    try:
        pw, browser, page = open_page(episode(lesson, style="paper"))
    except Exception as e:                          # no Edge / Playwright on this machine
        pytest.skip(f"no browser: {e}")
    try:
        parts = page.evaluate("window.__coverage()")
    finally:
        browser.close()
        pw.stop()
    bare = [q for q in parts if q["painted"] < 0.7]
    assert len(parts) > (55 if lesson == "yazilis" else 90) and not bare, bare


def test_slowed_words_take_twice_as_long_at_the_same_pitch(tmp_path):
    # owner, 2026-12-19: "slowed down by 50%, compensate for the voice frequency"
    import numpy as np
    import pyworld as pw
    import soundfile as sf
    from elifba.tts_arabic import WORD_SPEED, slowed

    fs = 44100
    t = np.arange(int(0.6 * fs)) / fs
    tone = sum(np.sin(2 * np.pi * 210 * k * t) / k for k in range(1, 8)) * np.hanning(len(t))
    sf.write(tmp_path / "a.wav", (0.3 * tone).astype(np.float32), fs)
    slowed(tmp_path / "a.wav", tmp_path / "b.wav")
    y, _ = sf.read(tmp_path / "b.wav")
    assert abs(len(y) / len(t) - 1 / WORD_SPEED) < 0.05
    f0, _ = pw.harvest(y.astype(np.float64), fs, frame_period=5.0)
    assert abs(np.median(f0[f0 > 0]) - 210) < 6
