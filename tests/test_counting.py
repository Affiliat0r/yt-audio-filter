"""The numbers films: one big painting, 1 to 20. The timeline is made in the browser, so
these open the page; they skip on a machine without Edge / Playwright or the voice files."""

import pytest


@pytest.fixture(scope="module", params=["nl", "en", "tr"])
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


def test_each_place_names_counts_and_names_again(film):
    a = film["info"]["audio"]
    for c in film["info"]["cells"]:
        n = c["n"]
        said = [(x["what"], x["n"]) for x in a if c["leave"] <= x["t"] < c["end"]]
        # from 11 on ten stand there already: "ten", and the counting goes on from there
        count = [("ten", 10)] + [("count", k) for k in range(11, n + 1)] if n > 10 else [("count", k) for k in range(1, n + 1)]
        assert said == [("name", n)] + count + ([("again", n)] if n > 1 else []), n


def test_a_number_is_said_while_its_thing_gets_its_colour(film):
    a = film["info"]["audio"]
    for c in film["cells"]:
        assert len(c["things"]) == c["n"]
        for k, q in enumerate(c["things"], 1):
            assert q["done"] == (c["n"] > 10 and k <= 10)
            if not q["done"]:
                t = next(x["t"] for x in a if x["what"] == "count" and x["n"] == k and x["t"] >= q["t0"] - 0.01)
                assert 0 <= t - q["t0"] <= 0.2, (c["n"], k)


def test_numerals_start_at_the_top_and_are_named_when_written(film):
    a = film["info"]["audio"]
    for c in film["cells"]:
        first, last = c["numeral"][0], c["numeral"][-1]
        assert first["from"][1] < 460, c["n"]                       # the numeral stands between about 275 and 805
        said = next(x["t"] for x in a if x["what"] == "name" and x["n"] == c["n"])
        assert 0 <= said - last["t1"] < 0.2


def test_everything_is_coloured_before_the_camera_leaves(film):
    if film["lang"] != "nl":
        pytest.skip("the same painting in every language")
    late = film["page"].evaluate("window.__probe.late()")
    assert all(q["end"] - q["late"] > 0.4 for q in late), late
