"""The rest of the dinosaur story of Uff0jT2zrUw (Al-Fatiha x10, Mishary Rashid Alafasy).

That upload stops at 8:39 because the recitation ended; the film it was laid over goes on
(hBe9-TOF3qI, "Tiny T-Rex: The Complete Movie", 15:25, the same frames at the same seconds).
This starts on a scene change 32 s before that end and runs on, all from the one source, so there
is no join to see. The source is 720p: Lanczos with a touch of sharpening measures like the picture
on the channel; Real-ESRGAN changes the faces. The sound is the same recitation, whole surahs only.

    python scripts/render_dino_rescue.py --preview   # 75 s
    python scripts/render_dino_rescue.py             # to the end, 7:18, after the owner's OK
"""
import subprocess
import sys
from pathlib import Path

from yt_audio_filter.ffmpeg_overlay import render_overlay

CACHE = Path("cache/fatiha")
START, END = 486.84, 925.1     # seconds in the film
SURAH = 51.906                 # one Al-Fatiha in the upload's own sound


def run(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", *args], check=True)


def main(preview: bool) -> None:
    length = 75.0 if preview else END - START
    name = "preview" if preview else "full"
    times = int(length // SURAH) + (1 if preview else 0)
    gap = 0.0 if preview else (length - times * SURAH) / times
    picture, sound = CACHE / f"picture_{name}.mp4", CACHE / f"sound_{name}.m4a"
    run("-ss", str(START), "-t", str(length), "-i", str(CACHE / "src.mp4"), "-an", "-vf",
        "scale=1920:1080:flags=lanczos,unsharp=5:5:0.25:5:5:0,setsar=1", "-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", "14", "-b:v", "0", "-pix_fmt", "yuv420p", str(picture))
    parts = "".join(f"[s{i}]atrim=0:{SURAH},asetpts=PTS-STARTPTS,afade=t=in:d=0.02,afade=t=out:st={SURAH - 0.05}:d=0.05,apad=pad_dur={gap:.3f}[p{i}];" for i in range(times))
    run("-i", str(CACHE / "orig.mp4"), "-filter_complex", f"[0:a]asplit={times}" + "".join(f"[s{i}]" for i in range(times)) + ";" + parts + "".join(f"[p{i}]" for i in range(times))
        + f"concat=n={times}:v=0:a=1,atrim=0:{length},afade=t=out:st={length - (2 if preview else 0.3)}:d={2 if preview else 0.3}[o]", "-map", "[o]", "-c:a", "aac", "-b:a", "192k", str(sound))
    out = Path(f"output/dino_rescue_{name}.mp4")
    render_overlay(video_path=picture, audio_path=sound, output_path=out, resolution=(1920, 1080), logo=(Path("assets/muziksiz_logo.png"), "top-left"), max_duration=None, force=True)
    print("Rendered:", out)


if __name__ == "__main__":
    main("--preview" in sys.argv)
