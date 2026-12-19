"""Two Toy Factory police renders where no footage repeats (owner, 2026-12-19:
"telkens een unieke video achter elkaar ... geen herhalingen van dezelfde video's").

Earlier police renders looped one 5-minute story. These join distinct police
stories end to end instead, each segment used once, and the visual is longer than
the recitation, so render_overlay never loops it. Every segment was screened on
contact sheets (one frame per 5 s) and checked against every other by a per-second
dHash, because Toy Factory re-uploads the same episode under several titles.

    python scripts/render_police_unique.py balad_ala      # Al-Balad -> Al-A'la, 9:48
    python scripts/render_police_unique.py tariq_inshiqaq # At-Tariq -> Al-Inshiqaq, 7:59

Published 2026-12-19 in the "Quran" playlist: GFpXyWSRHjQ (Balad -> A'la) and
XWB_htmhzDw (Tariq -> Inshiqaq), each with a police-train frame as thumbnail.

Audio: Othman Al-Haddad, cut from his full Juz Amma recitation (VYql3txo_vE) at the
pauses between surahs, every join checked by transcription (see
render_balad_ala.py and render_tariq_inshiqaq_snow.py for the cut points).
"""

import subprocess
import sys
from pathlib import Path

from yt_audio_filter.exceptions import OverlayError
from yt_audio_filter.ffmpeg_overlay import render_overlay
from yt_audio_filter.metadata import load_metadata

CACHE_DIR = Path("cache")
SRC_DIR = CACHE_DIR / "police"
FPS = 30

# (video id, start s, end s): the police stories, in play order. Left out after
# screening: TBekOLxbuHw and 0eXrCM9q7H0 (the Joker throughout), 1xAq6VqKu1Q's first
# story (the Joker) and second ("Thoms vs Chuggi"), hRhWnCylr7s after 3:53 (a Robocar
# Poli look-alike), Dx9Pb3kJ2CM 4:25 (a thief with a gun-like tool) and 11:15 on (a
# net cannon; also the same story as 89BoW-3W82k 0:00-3:10), bxFEDE9EqN4's jungle
# story (a thief holding a gun-like tool).
RENDERS = {
    "balad_ala": {
        "audio": CACHE_DIR / "audio_balad_ala_haddad.m4a",
        "metadata": Path("examples/metadata-surah-balad-ala-haddad-police.json"),
        "output": Path("output/balad_ala_haddad_police.mp4"),
        "segments": [
            ("YP5FJA5v4K8", 0.0, 310.0),      # "US Police": bank robbery, car and helicopter chase, arrest
            ("Dx9Pb3kJ2CM", 2.95, 162.2),     # police train chases a thief across the track (after the logo)
            ("Dx9Pb3kJ2CM", 553.4, 674.4),    # a thief runs from the bank into the fields and is caught
        ],
    },
    "tariq_inshiqaq": {
        "audio": CACHE_DIR / "audio_tariq_inshiqaq_haddad.m4a",
        "metadata": Path("examples/metadata-surah-tariq-inshiqaq-haddad-police.json"),
        "output": Path("output/tariq_inshiqaq_haddad_police.mp4"),
        "segments": [
            ("hRhWnCylr7s", 14.7, 233.5),     # zebra-car bank robbery, police chase, jail (opening preview skipped)
            ("bxFEDE9EqN4", 0.0, 169.4),      # police train after the ice-cream thieves
            ("XMDF5aHwAdw", 50.55, 155.5),    # a stolen suitcase at the fair, caught and returned
        ],
    },
}


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def cut(vid: str, start: float, end: float) -> Path:
    """One segment at 1920x1080, 30 fps, no audio, so the parts concat cleanly."""
    clip = CACHE_DIR / "police_cuts" / f"{vid}_{start:g}-{end:g}.mp4"
    if clip.exists():
        return clip
    clip.parent.mkdir(parents=True, exist_ok=True)
    src = SRC_DIR / f"video_{vid}.mp4"
    partial = clip.with_name(f"{clip.stem}.partial.mp4")
    vf = (f"scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
          f"fps={FPS},setsar=1")
    try:
        subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-ss", str(start), "-i", str(src),
                        "-t", str(end - start), "-an", "-vf", vf, "-c:v", "libx264", "-crf", "14",
                        "-preset", "fast", "-pix_fmt", "yuv420p", str(partial)], check=True)
        partial.replace(clip)
    finally:
        partial.unlink(missing_ok=True)
    return clip


def visual(name: str, segments: list) -> Path:
    seen = set()
    for vid, a, b in segments:
        for other, c, d in seen:
            if other == vid and a < d and c < b:
                raise OverlayError(f"{vid} {a}-{b} overlaps {c}-{d}: footage would repeat")
        seen.add((vid, a, b))
    clips = [cut(*s) for s in segments]
    out = CACHE_DIR / "police_cuts" / f"visual_{name}.mp4"
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{c.resolve().as_posix()}'\n" for c in clips), encoding="utf-8")
    subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c", "copy", str(out)], check=True)
    return out


def main(name: str) -> None:
    job = RENDERS[name]
    metadata = load_metadata(job["metadata"])
    if metadata.logo_path is None or not metadata.logo_path.exists():
        raise OverlayError(f"Logo file not found: {metadata.logo_path}")
    vis = visual(name, job["segments"])
    need, have = duration(job["audio"]), duration(vis)
    print(f"visual {have:.1f} s for audio {need:.1f} s")
    if have < need:
        raise OverlayError(f"visual is {need - have:.1f} s short: it would loop")
    job["output"].parent.mkdir(parents=True, exist_ok=True)
    render_overlay(video_path=vis, audio_path=job["audio"], output_path=job["output"], resolution=(1920, 1080),
                   logo=(metadata.logo_path, metadata.logo_position), max_duration=None, force=True)
    print("Rendered:", job["output"])


if __name__ == "__main__":
    main(sys.argv[1])
