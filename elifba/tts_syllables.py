"""Every letter with a fetha, a kesra and a damme in voice B's own voice, from Arabic
text-to-speech (owner, 2026-12-19: no more Diyanet speech-to-speech for the paper lessons).

A lone short syllable (بِ) is something the speech engine cannot say; the same syllable
with a long vowel (بي) is an ordinary one. So each letter's kesra and damme are said
long, as pairs in one Arabic utterance ("بي بو. تي تو. ..."), cut at the consonants, and
the vowel is then let go after ``SHORT`` seconds, which is what makes it short. The
fethas cost nothing: they are the beginnings of the letters' names (باء -> بَ) and of
ders 3's words, already spoken.

    python -m elifba.tts_syllables 1       # letters 1-14: the take, then the clips
    python -m elifba.tts_syllables 2       # letters 15-28
"""

from __future__ import annotations

import json
import subprocess
import sys

from pathlib import Path

from elifba.storyboard import JE
from elifba.tts_arabic import HARAKAT, NAMES, OUT, slowed, take

#: the letters as written before a long vowel
BASE = ["ا", "ب", "ت", "ث", "ج", "ح", "خ", "د", "ذ", "ر", "ز", "س", "ش", "ص",
        "ض", "ط", "ظ", "ع", "غ", "ف", "ق", "ك", "ل", "م", "ن", "ه", "و", "ي"]
assert len(BASE) == len(JE)


def pairs(half: int) -> list:
    out = []
    for i, b in enumerate(BASE):
        if (i < 14) != (half == 1):
            continue
        kesra, damme = ("إي", "أو") if b == "ا" else (b + "ي", b + "و")
        out.append((f"نا {kesra} {damme}" if b == "ن" else f"{kesra} {damme}"))
    return out


#: a syllable's whole length, and how its vowel lets go (seconds)
LENGTH, FADE = 0.46, 0.10
CLIPS = OUT / "syllables"
FS = 44100
#: letters whose name does not begin with their own consonant and a plain "a": the fetha is
#: the first syllable of one of ders 3's words, by its place in the words take
FROM_WORD = {"ا": 15, "س": 2, "ب": 3, "م": 1, "ج": 9, "ش": 12, "ع": 8}
#: غين is "ghayn": its "a" glides into the y at once (heard as غِ). Its consonant is kept and
#: the vowel comes from خاء, whose consonant is made at the same place, so the join is smooth
BORROWED = {"غ": "خ"}


def _take(name: str) -> tuple:
    import numpy as np
    base = OUT / "takes" / name
    data = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(base.with_suffix(".mp3")), "-ac", "1", "-ar", str(FS),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return data, np.frombuffer(raw, np.float32).astype(np.float64)


def _place(data: dict, item: int, part: int) -> tuple:
    """(start of the consonant, start of its vowel, start of the next consonant or the end)
    of syllable ``part`` of ``item`` in a take, from the character timestamps."""
    text, items, al = data["text"], data["items"], data["alignment"]
    st, en = al["character_start_times_seconds"], al["character_end_times_seconds"]
    pos = 0
    for it in items[:item]:
        pos = text.index(it, pos) + len(it)
    i = text.index(items[item], pos)
    end = i + len(items[item])
    if " " in items[item]:                                  # "بي بو": two characters a syllable
        starts = [j for j in range(i, end) if j == i or text[j - 1] == " "]
    else:                                                   # a name or a word: its consonants
        starts = [j for j in range(i, end) if text[j] not in HARAKAT]
    c = starts[part]
    if part == 0 and text[c + 1] == "ا":                    # باء: the vowel is the alif's
        return st[c], st[c + 1], st[starts[2]]
    if items[item] in NAMES and part == 0:                  # ألف, غين: the "a" is not written
        return st[c], st[c] + (0.02 if text[c] == "أ" else 0.4 * (st[c + 1] - st[c])), st[c + 1] + (0.04 if text[c] == "أ" else 0.10)
    nxt = st[starts[part + 1]] if part + 1 < len(starts) else en[end - 1] + 0.12
    return st[c], st[c + 1], nxt


def cut(data: dict, x, item: int, part: int, dst: Path, vowel_max: float | None = None) -> Path:
    """One syllable: the consonant as spoken, its vowel LENGTH long in all, dying away."""
    import numpy as np
    import soundfile as sf
    c, v, nxt = _place(data, item, part)
    hop = FS // 200
    env = np.sqrt(np.convolve(x ** 2, np.ones(hop) / hop, "same"))[::hop]
    def quiet(t: float, before: float, after: float) -> float:       # the start of the quiet near t
        a, b = max(0, int((t - before) * 200)), int((t + after) * 200) + 1
        w = env[a:b]
        return (a + int(np.nonzero(w <= 1.5 * w.min())[0][0])) / 200
    a = quiet(c, 0.06, 0.02) if part else max(0.0, c - 0.08)
    b = quiet(nxt, 0.06, 0.02)
    if vowel_max:
        b = min(b, v + vowel_max)
    elif " " not in data["items"][item] and "ا" not in data["items"][item][1:2]:
        # out of a word: the vowel's last 50 ms already lean into the next consonant, and
        # drawn out they were heard (شَ as "shaj", جَ as "ja'")
        b = max(v + 0.06, b - (0.08 if data["items"][item][0] == "أ" else 0.05))      # أَحَدَ: the h breathes in early
    elif data["items"][item].startswith("نا") and part == 0:
        b = max(v + 0.06, b - 0.08)                          # "نا ني": the next n hums into the a (heard "nan")
    seg = x[int(a * FS):int(b * FS)].copy()
    loud = np.nonzero(np.abs(seg) > np.abs(seg).max() * 10 ** (-38 / 20))[0]
    lead = loud[0]
    seg = seg[lead:loud[-1] + 1]
    onset = max(v - a - lead / FS, 0.03)
    vf = int(min(onset, len(seg) / FS - 0.04) * FS)
    cons, vowel = seg[:vf], seg[vf:]
    want = max(0.22, LENGTH - len(cons) / FS)
    if len(vowel) / FS < want:                               # drawn out, at the same pitch
        tmp, slow = dst.with_suffix(".v.wav"), dst.with_suffix(".s.wav")
        dst.parent.mkdir(parents=True, exist_ok=True)
        sf.write(tmp, vowel.astype(np.float32), FS)
        slowed(tmp, slow, speed=max(0.2, len(vowel) / FS / want), max_voiced=6.0)
        y, _ = sf.read(slow)
        y *= np.abs(vowel).max() / max(1e-9, float(np.abs(y).max()))
        tmp.unlink(); slow.unlink()
    else:
        y = vowel.copy()
    y = y[:int(want * FS)]
    xf = min(int(0.008 * FS), len(cons), len(y))
    ramp = np.linspace(0, 1, xf)
    y[:xf] = cons[len(cons) - xf:] * (1 - ramp) + y[:xf] * ramp
    y = np.concatenate([cons[:len(cons) - xf], y])
    f = min(int(FADE * FS), len(y) // 2)
    y[-f:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, f))
    g = int(0.004 * FS)
    y[:g] *= np.linspace(0, 1, g)
    y *= 0.9 / max(1e-9, float(np.abs(y).max()))
    dst.parent.mkdir(parents=True, exist_ok=True)
    sf.write(dst, y.astype(np.float32), FS)
    return dst


def borrow(i: int, j: int, dst: Path) -> Path:
    """Letter i's consonant (between vowels, in "غي غو", where it sounds longest) on letter
    j's "a" (from its name)."""
    import numpy as np
    import soundfile as sf
    data, x = _take(f"syllables{1 if i < 14 else 2}")
    c, v, _ = _place(data, i % 14, 1)
    other, _ = sf.read(syllable_file(JE[j], "fetha"))
    cj, vj, _ = _place(_take("names")[0], j, 0)
    vowel = other[int(max(0.03, vj - cj) * FS):]
    head = x[int(max(0.0, c - 0.03) * FS):int((v + 0.02) * FS)].copy()
    loud = np.nonzero(np.abs(head) > np.abs(head).max() * 10 ** (-30 / 20))[0]
    head = head[loud[0]:]
    rms = lambda y: float(np.sqrt(np.mean(y ** 2)) + 1e-9)
    head *= 0.9 * rms(vowel[:int(0.1 * FS)]) / rms(head)
    xf = min(int(0.02 * FS), len(head) // 2)
    ramp = np.linspace(0, 1, xf)
    y = np.concatenate([head[:-xf], head[-xf:] * (1 - ramp) + vowel[:xf] * ramp, vowel[xf:]])
    g = int(0.006 * FS); y[:g] *= np.linspace(0, 1, g)
    sf.write(dst, (y * 0.9 / np.abs(y).max()).astype(np.float32), FS)
    return dst


def syllable_file(letter: str, hareke: str) -> Path:
    """``letter`` (as in JE) with ``hareke`` (fetha / kesra / damme), cut once and kept."""
    i = JE.index(letter)
    dst = CLIPS / f"{i + 1}_{hareke}.wav"
    if dst.exists():
        return dst
    b = BASE[i]
    if hareke == "fetha" and b == "ن":
        data, x = _take("syllables2")
        return cut(data, x, i - 14, 0, dst)
    if hareke == "fetha" and b in FROM_WORD:
        data, x = _take("words")
        return cut(data, x, FROM_WORD[b] - 1, 1 if b == "م" else 0, dst)
    if b in BORROWED and hareke == "fetha":
        return borrow(i, BASE.index(BORROWED[b]), dst)
    if hareke == "fetha":
        data, x = _take("names")
        return cut(data, x, i, 0, dst)
    data, x = _take(f"syllables{1 if i < 14 else 2}")
    return cut(data, x, i % 14, (hareke == "damme") + (b == "ن"), dst)


#: a syllable's length inside a word (the last one keeps LENGTH)
IN_WORD = 0.27


def joined(parts: list, name: str) -> tuple:
    """A word said syllable by syllable, as ders 3's are: ``parts`` is [(letter, hareke), ...].
    Returns (wav, when each syllable starts)."""
    import numpy as np
    import soundfile as sf
    from elifba.tts_arabic import SYLLABLE_GAP
    dst = CLIPS / f"word_{name}.wav"
    out, onsets, t = [], [], 0.0
    for k, (letter, hareke) in enumerate(parts):
        y, _ = sf.read(syllable_file(letter, hareke))
        if k < len(parts) - 1:
            # in a word a short vowel must be short: at a lone syllable's length سُبُلَ was
            # heard "soobooola", and in Arabic a long vowel makes another word
            y = y[:int(IN_WORD * FS)]
            f = int(0.06 * FS); y[-f:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, f))
        y = y * 0.12 / (float(np.sqrt(np.mean(y ** 2))) + 1e-9)         # equally loud
        onsets.append(round(t, 3))
        out += [y, np.zeros(int(SYLLABLE_GAP * FS))]
        t += len(y) / FS + SYLLABLE_GAP
    x = np.concatenate(out[:-1])
    if not dst.exists():
        sf.write(dst, (x * 0.9 / np.abs(x).max()).astype(np.float32), FS)
    return dst, onsets


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    half = int(sys.argv[1])
    items = pairs(half)
    text = ". ".join(items) + "."
    print(len(text), "characters", text)
    if "--dry" not in sys.argv:
        base = take(f"syllables{half}", items)
        print(base)
