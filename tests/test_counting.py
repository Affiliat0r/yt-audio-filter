"""The numbers films: one big painting, 1 to 20. The timeline is made in the browser, so
these open the page; they skip on a machine without Edge / Playwright or the voice files."""

import pytest


@pytest.fixture(scope="module", params=["nl", "en", "tr", "ar"])
def film(request):
    from counting.render import open_page, voice
    try:
        durs = voice(request.param)
        pw, browser, page, _ = open_page(request.param)
    except Exception as e:                          # no recordings, no Edge or no Playwright here
        pytest.skip(f"cannot open the film: {e}")
    try:
        info = page.evaluate("window.__film")
        strokes = page.evaluate("""() => window.__probe.cells.map((c) => ({ n: c.n, end: c.end,
            numeral: c.num.map((s) => ({ t0: s.t0, t1: s.t1, from: s.pts[0], to: s.pts[s.pts.length - 1] })),
            things: c.things.map((q) => ({ done: q.done, t0: q.done ? null : q.strokes[0].t0, t1: q.done ? null : q.strokes[q.strokes.length - 1].t1 })) }))""")
        yield {"lang": request.param, "durs": durs, "info": info, "cells": strokes, "page": page}
    finally:
        browser.close()
        pw.stop()


def test_five_minutes_at_most(film):
    assert 240 < film["info"]["duration"] <= 300


def test_no_two_words_at_once_and_all_twenty_once_more_at_the_end(film):
    a = film["info"]["audio"]
    for x, y in zip(a, a[1:]):
        assert y["t"] >= x["t"] + film["durs"][x["n"] - 1] - 0.01, (x, y)
    assert [x["n"] for x in a if x["what"] == "recap"] == list(range(1, 21))


def test_every_word_is_said_once_in_a_place(film):
    """Owner, 2026-12-25: the number, a pause and the number again is annoying here (it is
    Elif-Ba's way, not this one's). So no name before the count and none after it."""
    a = film["info"]["audio"]
    for c in film["info"]["cells"]:
        n = c["n"]
        said = [(x["what"], x["n"]) for x in a if c["leave"] <= x["t"] < c["end"]]
        # from 11 on ten stand there already: "ten", and the counting goes on from there
        count = [("ten", 10)] + [("count", k) for k in range(11, n + 1)] if n > 10 else [("count", k) for k in range(1, n + 1)]
        assert said == count, n


def test_a_number_is_said_while_its_thing_gets_its_colour(film):
    a = film["info"]["audio"]
    for c in film["cells"]:
        assert len(c["things"]) == c["n"]
        for k, q in enumerate(c["things"], 1):
            assert q["done"] == (c["n"] > 10 and k <= 10)
            if not q["done"]:
                t = next(x["t"] for x in a if x["what"] == "count" and x["n"] == k and x["t"] >= q["t0"] - 0.01)
                assert 0 <= t - q["t0"] <= 0.2, (c["n"], k)


def test_numerals_start_at_the_top_and_light_up_when_their_number_is_said(film):
    a = film["info"]["audio"]
    lit = film["page"].evaluate("window.__probe.cells.map((c) => c.pulses.filter((p) => p.id === 21).map((p) => p.t))")
    for c, t in zip(film["cells"], lit):
        if film["lang"] != "ar":                                    # the Arabic 8 is written from its left foot up
            assert c["numeral"][0]["from"][1] < 460, c["n"]         # the numeral stands between about 275 and 805
        said = [x["t"] for x in a if x["what"] == "count" and x["n"] == c["n"] and x["t"] < c["end"]][-1]
        assert len(t) == 1 and abs(t[0] - said) < 0.1 and said > c["numeral"][-1]["t1"], c["n"]


def test_arabic_runs_from_right_to_left(film):
    """The number line, the numeral beside its things and the counting all start at the right;
    inside a number the tens still come first and stand on the left (a school lesson shows it)."""
    got = film["page"].evaluate("""() => window.__probe.cells.map((c) => ({ n: c.n, X: c.X, xs: c.things.map((q) => q.x),
        num: c.num.map((s) => s.pts.reduce((a, p) => a + p[0], 0) / s.pts.length) }))""")
    sign = -1 if film["lang"] == "ar" else 1
    assert sign * (got[1]["X"] - got[0]["X"]) > 0
    for c in got:
        middle = sum(c["num"]) / len(c["num"])
        assert all(sign * (x - middle) > 0 for x in c["xs"]), c["n"]
        if c["n"] > 6:
            assert sign * (c["xs"][1] - c["xs"][0]) > 0, c["n"]
        if c["n"] >= 10:
            assert c["num"][0] < c["num"][-1], c["n"]


def test_nothing_reaches_out_of_the_frame(film):
    box = film["page"].evaluate("""() => window.__probe.cells.map((c) => { const p = c.num.flatMap((s) => s.pts);
        return [c.n, Math.min(...p.map((q) => q[0] - q[2])), Math.max(...p.map((q) => q[0] + q[2])), Math.min(...p.map((q) => q[1] - q[2])), Math.max(...p.map((q) => q[1] + q[2]))]; })""")
    for n, x0, x1, y0, y1 in box:
        assert x0 > 40 and x1 < 1880 and y0 > 120 and y1 < 960, (n, x0, x1, y0, y1)


def test_everything_is_coloured_before_the_camera_leaves(film):
    if film["lang"] != "nl":
        pytest.skip("the same painting in every language")
    late = film["page"].evaluate("window.__probe.late()")
    assert all(q["end"] - q["late"] > 0.4 for q in late), late
