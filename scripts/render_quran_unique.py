"""Recitations over Toy Factory stories where no footage repeats (owner, 2026-12-19:
"telkens een unieke video achter elkaar ... geen herhalingen van dezelfde video's").

Earlier police renders looped one 5-minute story. These join distinct stories
end to end instead, each segment used once, and the visual is longer than
the recitation, so render_overlay never loops it. Every segment was screened on
contact sheets (one frame per 5 s) and checked against every other by a per-second
dHash, because Toy Factory re-uploads the same episode under several titles.

    python scripts/render_quran_unique.py balad_ala           # police, Al-Balad -> Al-A'la, 9:48
    python scripts/render_quran_unique.py tariq_inshiqaq      # police, At-Tariq -> Al-Inshiqaq, 7:59
    python scripts/render_quran_unique.py mutaffifin_infitar  # fire trucks, Al-Mutaffifin -> Al-Infitar, 7:22
    python scripts/render_quran_unique.py naziat_naba        # police, An-Nazi'at -> An-Naba, 9:25
    ... --upload PLAYLIST_ID   # publish the finished render, after the owner's OK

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

# (video id, start s, end s): the police stories, in play order. Left out after
# screening: TBekOLxbuHw and 0eXrCM9q7H0 (the Joker throughout), 1xAq6VqKu1Q's first
# story (the Joker) and second ("Thoms vs Chuggi"), hRhWnCylr7s after 3:53 (a Robocar
# Poli look-alike), Dx9Pb3kJ2CM 4:25 (a thief with a gun-like tool) and 11:15 on (a
# net cannon; also the same story as 89BoW-3W82k 0:00-3:10), bxFEDE9EqN4's jungle
# story (a thief holding a gun-like tool).
# Fire trucks: gXN8YJy3byw is already used (Al-Baqarah 1-16); thWKhlRenik and
# WbpP1E4lOZA star Robocar Poli look-alikes.
# 8CqFneQqJ3I ("Limit Your Speed") is new to the channel (checked 2026-12-29 against every
# earlier recitation render). Left out that day: S5Q8-its6Ts, oldNlv3IZfc (their police cars
# are in xTVfr5zFxCo_hRhWnCylr7s), xtRrF8N4er4 (in An-Nas -> At-Takathur), GBGDPPUQFlI and
# fZu4gN6GDKA (the zebra-car robbery of At-Tariq).
RENDERS = {
    # Checked 2027-01-02 against every fingerprint. Left out of xoibkyd7sEA: 0:26-0:30 ("Stupid
    # Gang" on screen), 6:20-9:28 (Santa). FyWkNIfcCX4 0:00-3:05: its police train has an angry face with fangs. R3sleXy-uB4 is mostly published already, and has the Joker.
    "naziat_naba": {
        "audio": CACHE_DIR / "audio_naziat_naba_haddad.m4a",  # An-Nazi'at 301.5-566.4, An-Naba 0-299.6
        "metadata": Path("examples/metadata-surah-naziat-naba-haddad-police.json"),
        "output": Path("output/naziat_naba_haddad_police.mp4"),
        "fps": 24,
        "thumb_at": 70.0,  # check this frame before publishing
        "segments": [
            ("xoibkyd7sEA", 30.54, 190.0),    # helicopter thieves lift houses away; the police bring them back
            ("xoibkyd7sEA", 569.25, 808.0),   # a runaway thief hides in a school; a policeman takes him back
            ("0fray-oBlfA", 1.7, 169.9),      # "Funny Thief": caught by the windmill
        ],
    },
    "takwir_abasa": {
        "audio": CACHE_DIR / "audio_takwir_abasa_haddad.m4a",  # At-Takwir 837.0-1003.0, Abasa 566.5-837.0
        "metadata": Path("examples/metadata-surah-takwir-abasa-haddad-police.json"),
        "output": Path("output/takwir_abasa_haddad_police.mp4"),
        "fps": 24,
        "thumb_at": 142.5,  # check this frame before publishing
        "segments": [
            ("8CqFneQqJ3I", 777.5, 942.0),    # a thief takes a tractor and a boat; police cars catch him
            ("8CqFneQqJ3I", 95.83, 191.25),   # a policeman and his helicopter stop two street racers
            ("8CqFneQqJ3I", 191.25, 381.29),  # a policeman stops a bag thief; ride on the golden train
        ],
    },
    "mutaffifin_infitar": {
        "audio": CACHE_DIR / "audio_mutaffifin_infitar_haddad.m4a",
        "metadata": Path("examples/metadata-surah-mutaffifin-infitar-haddad-fire.json"),
        "output": Path("output/mutaffifin_infitar_haddad_fire.mp4"),
        "sources": CACHE_DIR / "fire",
        "fps": 24,  # as the sources; 30 would repeat every fourth frame
        "thumb_at": 395.0,  # the finished truck in front of the fire station
        "segments": [
            ("IbwY_lmXGs4", 0.0, 182.42),     # "Super Fire Service": a fire train puts out a burning boat
            ("37eI40T68qc", 353.83, 497.6),   # "Rescue the Thief": a fire engine's ladder saves him, police arrest
            ("_cx8yFD76_k", 5.5, 137.1),      # a fire truck is built and puts out fires; the audio ends at 121.9
        ],
    },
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


def cut(src_dir: Path, fps: int, vid: str, start: float, end: float) -> Path:
    """One segment at 1920x1080, one frame rate, no audio, so the parts concat cleanly."""
    clip = src_dir.with_name(src_dir.name + "_cuts") / f"{vid}_{start:g}-{end:g}.mp4"
    if clip.exists():
        return clip
    clip.parent.mkdir(parents=True, exist_ok=True)
    src = src_dir / f"video_{vid}.mp4"
    partial = clip.with_name(f"{clip.stem}.partial.mp4")
    vf = (f"scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
          f"fps={fps},setsar=1")
    try:
        subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-ss", str(start), "-i", str(src),
                        "-t", str(end - start), "-an", "-vf", vf, "-c:v", "libx264", "-crf", "14",
                        "-preset", "fast", "-pix_fmt", "yuv420p", str(partial)], check=True)
        partial.replace(clip)
    finally:
        partial.unlink(missing_ok=True)
    return clip


def visual(name: str, job: dict) -> Path:
    segments, src_dir = job["segments"], job.get("sources", CACHE_DIR / "police")
    seen = set()
    for vid, a, b in segments:
        for other, c, d in seen:
            if other == vid and a < d and c < b:
                raise OverlayError(f"{vid} {a}-{b} overlaps {c}-{d}: footage would repeat")
        seen.add((vid, a, b))
    clips = [cut(src_dir, job.get("fps", 30), *s) for s in segments]
    out = clips[0].parent / f"visual_{name}.mp4"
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
    vis = visual(name, job)
    need, have = duration(job["audio"]), duration(vis)
    print(f"visual {have:.1f} s for audio {need:.1f} s")
    if have < need:
        raise OverlayError(f"visual is {need - have:.1f} s short: it would loop")
    job["output"].parent.mkdir(parents=True, exist_ok=True)
    render_overlay(video_path=vis, audio_path=job["audio"], output_path=job["output"], resolution=(1920, 1080),
                   logo=(metadata.logo_path, metadata.logo_position), max_duration=None, force=True)
    print("Rendered:", job["output"])


def publish(name: str, playlist_id: str) -> None:
    """Upload the finished render, with one of its own frames as thumbnail."""
    from yt_audio_filter.uploader import authenticate_youtube, set_thumbnail, upload_with_explicit_metadata

    job = RENDERS[name]
    md = load_metadata(job["metadata"])
    thumb = job["output"].with_name(job["output"].stem + "_thumb.jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(job["thumb_at"]), "-i", str(job["output"]), "-frames:v", "1",
                    "-vf", "scale=1280:720", "-q:v", "2", str(thumb)], check=True)
    vid = upload_with_explicit_metadata(job["output"], md.render_title(), md.render_description(), md.tags,
                                        md.category_id, md.privacy_status, playlist_id)
    print("UPLOADED", vid, "thumbnail:", set_thumbnail(authenticate_youtube(), vid, thumb))


if __name__ == "__main__":
    if "--upload" in sys.argv:
        publish(sys.argv[1], sys.argv[sys.argv.index("--upload") + 1])
    else:
        main(sys.argv[1])
