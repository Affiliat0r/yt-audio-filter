"""The numbers 1-20 spoken by Google Cloud Text-to-Speech, for the numbers videos
(owner, 2026-12-19: the Commons recordings re-voiced as voice B sounded "abysmal";
use Google's TTS instead). Only the numbers: Diyanet's letters and the besmele stay
human recordings.

    python -m elifba.tts_google --list nl            # the voices Google offers for nl-NL
    python -m elifba.tts_google --audition           # 1, 2, 3 in a few voices per language
    python -m elifba.tts_google                      # -> elifba/audio/numbers_google/<lang>/<n>.wav
    python -m elifba.render getallen --style paper --voice google

Auth, the first that is there:
  * an API key in ``~/.yt-audio-filter/google_tts_key.txt`` (or ``GOOGLE_TTS_API_KEY``),
    from a Cloud project with the Text-to-Speech API enabled;
  * OAuth with the repo's ``client_secrets.json`` and the cloud-platform scope, token kept in
    ``~/.yt-audio-filter/google_tts_token.json``; the project to bill goes in
    ``GOOGLE_CLOUD_PROJECT``.
REST reference: https://cloud.google.com/text-to-speech/docs/reference/rest
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

from elifba.fetch_numbers import WORDS
from elifba.storyboard import AUDIO

API = "https://texttospeech.googleapis.com/v1"
CONF = Path.home() / ".yt-audio-filter"
OUT = AUDIO / "numbers_google"
LANG_CODE = {"nl": "nl-NL", "tr": "tr-TR", "en": "en-US"}
#: one warm, clear voice per language (Chirp 3 HD: Google's most natural voices)
VOICE = {"nl": "nl-NL-Chirp3-HD-Leda", "tr": "tr-TR-Chirp3-HD-Leda", "en": "en-US-Chirp3-HD-Leda"}
AUDITION = ["Leda", "Aoede", "Kore", "Zephyr", "Achernar", "Sulafat"]
#: a little slower than conversation, for three-year-olds
RATE = 0.9


def _auth() -> dict:
    key = os.environ.get("GOOGLE_TTS_API_KEY")
    if not key and (CONF / "google_tts_key.txt").exists():
        key = (CONF / "google_tts_key.txt").read_text(encoding="utf-8").strip()
    if key:
        return {"x-goog-api-key": key}
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
    tok = CONF / "google_tts_token.json"
    creds = Credentials.from_authorized_user_file(str(tok), scopes) if tok.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        creds = InstalledAppFlow.from_client_secrets_file(str(CONF / "client_secrets.json"), scopes).run_local_server(port=0)
    tok.write_text(creds.to_json(), encoding="utf-8")
    headers = {"Authorization": f"Bearer {creds.token}"}
    if os.environ.get("GOOGLE_CLOUD_PROJECT"):
        headers["x-goog-user-project"] = os.environ["GOOGLE_CLOUD_PROJECT"]
    return headers


def _call(method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(API + path, method=method, headers={**_auth(), "Content-Type": "application/json"},
                                 data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Text-to-Speech {e.code}: {e.read().decode(errors='replace')[:600]}")


def voices(lang: str) -> list:
    return _call("GET", f"/voices?languageCode={LANG_CODE[lang]}").get("voices", [])


def say(text: str, lang: str, voice: str, dst: Path, rate: float = RATE) -> Path:
    """One utterance as a 48 kHz mono WAV, silence trimmed at both ends."""
    body = {"input": {"text": text},
            "voice": {"languageCode": LANG_CODE[lang], "name": voice},
            "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 48000, "speakingRate": rate}}
    audio = base64.b64decode(_call("POST", "/text:synthesize", body)["audioContent"])
    dst.parent.mkdir(parents=True, exist_ok=True)
    raw = dst.with_suffix(".raw.wav")
    raw.write_bytes(audio)
    trim = ("silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,"
            "areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,areverse")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", trim, "-ac", "1", str(dst)], check=True)
    raw.unlink()
    return dst


def spoken(lang: str, n: int) -> str:
    word = WORDS[lang][n - 1]
    return word[0].upper() + word[1:] + "."


def build(langs, force: bool = False) -> None:
    for lang in langs:
        for n in range(1, 21):
            dst = OUT / lang / f"{n}.wav"
            if dst.exists() and not force:
                continue
            say(spoken(lang, n), lang, VOICE[lang], dst)
            print(lang, n, spoken(lang, n), "->", dst.relative_to(AUDIO.parent), flush=True)
    (OUT / "voices.json").write_text(json.dumps({l: VOICE[l] for l in langs}, indent=1), encoding="utf-8")


def audition(langs) -> list:
    """Per language one file: each candidate voice says 1, 2, 3, with a beep-free gap."""
    outs = []
    for lang in langs:
        parts = []
        for name in AUDITION:
            voice = f"{LANG_CODE[lang]}-Chirp3-HD-{name}"
            for n in (1, 2, 3):
                parts.append(say(spoken(lang, n), lang, voice, OUT / "audition" / lang / f"{name}_{n}.wav"))
        lst = OUT / "audition" / f"{lang}.txt"
        gap = OUT / "audition" / "gap.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "0.6",
                        str(gap)], check=True)
        lines = []
        for i, p in enumerate(parts):
            lines += [f"file '{p.resolve().as_posix()}'", f"file '{gap.resolve().as_posix()}'"]
            if i % 3 == 2:
                lines.append(f"file '{gap.resolve().as_posix()}'")
        lst.write_text("\n".join(lines) + "\n", encoding="utf-8")
        out = OUT / "audition" / f"audition_{lang}.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-b:a", "128k",
                        str(out)], check=True)
        outs.append(out)
        print(out, "voices in order:", ", ".join(AUDITION))
    return outs


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("langs", nargs="*", default=["nl", "tr", "en"])
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--audition", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.list:
        for lang in a.langs:
            for v in voices(lang):
                print(v["name"], v.get("ssmlGender"), v.get("naturalSampleRateHertz"))
    elif a.audition:
        audition(a.langs)
    else:
        build(a.langs, a.force)
