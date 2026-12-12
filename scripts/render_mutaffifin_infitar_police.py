"""One-off render: Al-Mutaffifin then Al-Infitar — in that order, as the owner
asked ("Al Mutaffifeen til Al Infitaar") — recited by Othman Al-Haddad, over the
police part of a Toy Factory video.

Audio: cut from his full Juz Amma recitation (VYql3txo_vE) in the pauses between
surahs, each surah with its own besmele; every join checked by transcription
(faster-whisper) — cache/audio_mutaffifin_infitar_haddad.m4a, 7:22:
    Al-Mutaffifin  1143.2 - 1445.6 s   (Al-Inshiqaq's besmele starts at 1446.5)
    Al-Infitar     1003.0 - 1143.2 s

Visual: "Police VS Thief - Toy Factory" (Kgm4PY76G3A, 1080p), 0 - 313 s only: the
police chase the thief to the beach and back to jail. After that the video turns
to a chicken story with the Joker (a DC character, and a clown villain), so it is
left out. 5:13, looped. A 1080p source is not upscaled.
"""

import subprocess
from pathlib import Path

from yt_audio_filter.exceptions import OverlayError
from yt_audio_filter.ffmpeg_overlay import render_overlay
from yt_audio_filter.metadata import load_metadata
from yt_audio_filter.youtube import download_stream

CACHE_DIR = Path("cache")
AUDIO_PATH = CACHE_DIR / "audio_mutaffifin_infitar_haddad.m4a"
VISUAL_ID = "Kgm4PY76G3A"
VISUAL_END = 313.0
OUTPUT_PATH = Path("output/mutaffifin_infitar_haddad_police.mp4")
METADATA_PATH = Path("examples/metadata-surah-mutaffifin-infitar-haddad-police.json")


def police_clip() -> Path:
    """The police story alone (re-encoded so the cut is frame-accurate)."""
    clip = CACHE_DIR / f"video_{VISUAL_ID}_police.mp4"
    if clip.exists():
        return clip
    source = download_stream(url=f"https://www.youtube.com/watch?v={VISUAL_ID}", output_dir=CACHE_DIR, mode="video-only")
    partial = clip.with_name(f"{clip.stem}.partial{clip.suffix}")
    try:
        subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", str(source), "-t", str(VISUAL_END), "-an",
                        "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", str(partial)],
                       check=True)
        partial.replace(clip)
    finally:
        partial.unlink(missing_ok=True)
    return clip


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    metadata = load_metadata(METADATA_PATH)
    print("[1/2] Cutting the police story...")
    video_path = police_clip()
    print("[2/2] Rendering overlay...")
    if metadata.logo_path is None or not metadata.logo_path.exists():
        raise OverlayError(f"Logo file not found: {metadata.logo_path}")
    render_overlay(video_path=video_path, audio_path=AUDIO_PATH, output_path=OUTPUT_PATH, resolution=(1920, 1080),
                   logo=(metadata.logo_path, metadata.logo_position), max_duration=None, force=True)
    print("Rendered:", OUTPUT_PATH)


if __name__ == "__main__":
    main()
