"""When each syllable starts in Diyanet's recordings of the paper lessons' words, so the brush
can point at it: a phoneme recogniser's frames, aligned to the word's known consonants and
vowels (Viterbi). Written to data/word_onsets.json, which is committed.

    python -m elifba.word_onsets       # needs torch >= 2.6 and transformers (a venv of its own)

``--hear`` prints what the recogniser hears in every sound of ders 4 and 5 instead: the check
that Whisper cannot do. Whisper guesses the nearest word; this writes the sounds (2026-12-26:
the TTS said مَثَلَ as "masala" and لُ as "la", and Whisper had passed the words)."""

from __future__ import annotations

import json
import subprocess
import sys

import numpy as np

from elifba import storyboard as sb

MODEL = "facebook/wav2vec2-lv-60-espeak-cv-ft"
OUT = sb.ROOT / "data" / "word_onsets.json"
VOWELS = {"َ": "a aː ɑ ɑː æ ɛ ɛː e eː ɐ ə".split(), "ِ": "i iː ɪ e eː".split(), "ُ": "u uː ʊ o oː".split()}
CONS = {"ب": "b p", "ت": "t d", "ث": "θ s f", "ج": "dʒ ʒ", "ح": "ħ h x", "خ": "x χ h r", "د": "d t", "ذ": "ð z d",
        "ر": "r ɾ ɹ", "ز": "z", "س": "s", "ش": "ʃ", "ص": "s sˤ", "ض": "d dˤ v", "ط": "t tˤ b", "ظ": "ð z v",
        "ع": "ʕ ʔ h r q", "غ": "ɣ r ɡ", "ف": "f", "ق": "q k", "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h",
        "و": "w v", "ي": "j", "ا": "ʔ"}


def recogniser():
    import torch
    from huggingface_hub import hf_hub_download
    from transformers import AutoFeatureExtractor, AutoModelForCTC
    fe, m = AutoFeatureExtractor.from_pretrained(MODEL), AutoModelForCTC.from_pretrained(MODEL).eval()
    vocab = json.load(open(hf_hub_download(MODEL, "vocab.json"), encoding="utf-8"))

    def run(path):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                             capture_output=True, check=True).stdout
        x = np.concatenate([np.zeros(8000, np.float32), np.frombuffer(raw, np.float32), np.zeros(8000, np.float32)])
        with torch.no_grad():
            return m(**fe(x, sampling_rate=16000, return_tensors="pt")).logits[0].log_softmax(-1).numpy()
    return run, vocab


def heard(logp, vocab) -> str:
    names, out, prev = {v: k for k, v in vocab.items()}, [], None
    for i in logp.argmax(-1):
        if i != prev and not names[i].startswith("<"):
            out.append(names[i])
        prev = i
    return " ".join(out)


def onsets(word: str, logp, vocab) -> list:
    """Seconds into the recording at which each syllable of ``word`` starts."""
    blank = vocab["<pad>"]
    sets = [(blank,)]
    for i in range(0, len(word), 2):
        for want in (CONS[word[i]].split(), VOWELS[word[i + 1]]):
            sets += [tuple(vocab[p] for p in want if p in vocab), (blank,)]
    e = np.stack([np.logaddexp.reduce(logp[:, list(s)], axis=1) for s in sets], 1)
    e = np.maximum(e, -12)
    T, N = e.shape
    best, back = np.full((T, N), -1e9), np.zeros((T, N), int)
    best[0, 0], best[0, 1] = e[0, 0], e[0, 1]
    for t in range(1, T):
        for n in range(N):
            prev = [n] + ([n - 1] if n else []) + ([n - 2] if n % 2 and n >= 3 else [])
            b = max(prev, key=lambda p: best[t - 1, p])
            best[t, n], back[t, n] = best[t - 1, b] + e[t, n], b
    n = N - 1 if best[-1, -1] >= best[-1, -2] else N - 2
    path = [n]
    for t in range(T - 1, 0, -1):
        n = back[t, n]
        path.append(n)
    path = path[::-1]
    first = [path.index(4 * k + 1) if 4 * k + 1 in path else path.index(4 * k + 3) for k in range(len(word) // 2)]
    return [round(max(0.0, f * 0.02 - 0.5), 2) for f in first]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    run, vocab = recogniser()
    if "--hear" in sys.argv:
        for lesson in ("yazilis", "harekeli"):
            for it in sb.LESSONS[lesson][1]():
                for f in it.get("forms") or [it]:
                    print(lesson, f["text"], "|", f["sound"].name, "|", heard(run(f["sound"]), vocab), flush=True)
        return
    out = {}
    for it in sb.yazilis_items()[:15] + [i for i in sb.harekeli_items() if "forms" not in i]:
        lp = run(it["sound"])
        out[it["text"]] = onsets(it["text"], lp, vocab)
        print(it["text"], out[it["text"]], heard(lp, vocab), flush=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
