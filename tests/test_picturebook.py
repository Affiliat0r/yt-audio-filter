"""The picture book: painted, said once, then written; the page turns; Arabic opens from the right.
These open the page; they skip on a machine without Edge / Playwright."""

import pytest

LANGS = ["nl", "en", "tr", "ar"]


@pytest.fixture(scope="module", params=[(lang, n) for n in (1, 2) for lang in LANGS], ids=lambda q: f"{q[0]}{q[1]}")
def book(request):
    from picturebook.render import open_page
    try:
        pw, browser, page, errors, pages = open_page(request.param[0], None, request.param[1])
    except Exception as e:                          # no Edge or no Playwright here
        pytest.skip(f"cannot open the book: {e}")
    try:
        got = page.evaluate("""() => window.__probe.pages.map((p) => ({ text: p.text, turn: p.turn, open: p.open, said: p.said, written: p.written, end: p.end,
            pic: p.parts.flatMap((q) => q.strokes).map((s) => [s.X, s.t0, s.t1, Math.max(...s.pts.map((a) => Math.max(Math.abs(a[0]), Math.abs(a[1]))))]),
            word: p.word.strokes.map((s) => ({ X: s.X, t0: s.t0, x0: Math.min(...s.pts.map((a) => a[0] - a[2])), x1: Math.max(...s.pts.map((a) => a[0] + a[2])),
              y0: Math.min(...s.pts.map((a) => a[1] - a[2])), y1: Math.max(...s.pts.map((a) => a[1] + a[2])) })) }))""")
        yield {"lang": request.param[0], "info": page.evaluate("window.__film"), "pages": got, "rows": pages, "errors": errors}
    finally:
        browser.close()
        pw.stop()


def test_each_word_is_said_once_after_the_picture_and_before_it_is_written(book):
    n = len(book["pages"])
    assert [a["n"] for a in book["info"]["audio"] if a["what"] == "word"] == list(range(n))
    assert [a["n"] for a in book["info"]["audio"] if a["what"] == "again"] == list(range(n))[::-1]   # leafing back, once more
    for p in book["pages"]:
        assert max(s[2] for s in p["pic"]) < p["said"] < min(s["t0"] for s in p["word"]), p["text"]


def test_a_page_turns_only_when_the_brush_is_done(book):
    for a, b in zip(book["pages"], book["pages"][1:]):
        assert b["turn"] >= a["written"] + 0.3
        assert min(s[1] for s in b["pic"]) > b["open"]                  # nothing painted on a page still in the air


def test_twenty_pages_fit_in_six_minutes(book):
    """Owner, 2026-12-25: twenty words, up to six minutes."""
    assert len(book["pages"]) == 20 and book["info"]["duration"] <= 360


def test_arabic_opens_from_the_right(book):
    side = -1 if book["lang"] == "ar" else 1
    for p in book["pages"]:
        assert all(s[0] == -side * 500 for s in p["pic"]) and all(s["X"] == side * 500 for s in p["word"]), p["text"]


def test_words_and_pictures_stay_on_their_page(book):
    for p in book["pages"]:
        assert max(s[3] for s in p["pic"]) < 400, p["text"]
        assert min(s["x0"] for s in p["word"]) > -460 and max(s["x1"] for s in p["word"]) < 460, p["text"]
        assert min(s["y0"] for s in p["word"]) > -480 and max(s["y1"] for s in p["word"]) < 480, p["text"]


def test_every_letter_of_the_twenty_words_exists_and_no_error(book):
    assert not book["errors"], book["errors"][:2]


def test_arabic_words_have_a_written_order():
    from picturebook.arabic import DATA, ORDER
    from picturebook.render import WORDS, WORDS2
    import json
    have = json.loads(DATA.read_text(encoding="utf-8"))
    for w in WORDS + WORDS2:
        assert w[4] in ORDER and w[4] in have, w[0]
        assert have[w[4]]["missed"] == (61 if w[0] == "plane" else 1 if w[0] == "train" else 0), w[0]   # plane: its hamza, traced after the rest; else the strokes leave no part unpainted
