"""The words of the picture book in a free voice (a stand-in), as it is: the owner disliked the child shift.

Voice B (ElevenLabs) has no credits until 2027-01-12; the owner chose to build with a free
voice and put voice B in before anything goes online (2026-12-25). All words of a language are
said in one go and cut apart, as in ``counting/voice_ar.py``.

    python -m picturebook.voice            # -> elifba/audio/picturebook/<lang>/<picture>.wav
"""

from __future__ import annotations

import hashlib
import sys

from counting.voice_ar import build
from picturebook.render import LANGS, VOICE, WORDS, WORDS2

VOICES = {"nl": "nl-NL-FennaNeural", "en": "en-US-JennyNeural", "tr": "tr-TR-EmelNeural", "ar": "ar-SA-ZariyahNeural"}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for lang in [a for a in sys.argv[1:] if a in LANGS] or LANGS:
        for book in (WORDS, WORDS2):
            words = [w[1 + LANGS.index(lang)] for w in book]
            key = hashlib.sha1("|".join(words).encode()).hexdigest()[:8]         # other words, another take
            build(VOICES[lang], VOICE / lang, words, [w[0] for w in book], VOICE / "takes" / f"{lang}_{VOICES[lang]}_{key}", "، " if lang == "ar" else ", ", child=False)
            print(lang, "done:", " ".join(words))
