"""One video joined from single episodes of different sources, with the music removed.

For a series whose compilations are used up (Gecko TR, docs/lessons-learned.md,
2026-12-24): what is left unpublished sits as one episode here and one there.

    python scripts/render_joined_episodes.py gecko_dec24                    # render only
    python scripts/render_joined_episodes.py gecko_dec24 --upload PLAYLIST  # publish it, after the owner's OK

Sources are read from cache/joined/video_<id>.mp4 (1080p with sound). Each
episode is cut without its intro card and end black, joined in one encode, then
goes through the same music removal as every cartoon. The description gets one
``Original:`` line per source, so the duplicate check sees all of them.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

SRC = ROOT / "cache" / "joined"

JOBS = {
    # whole videos ("whole": no cutting or re-timing), made here because YouTube bot-blocked the
    # normal chain while the files were already on disk
    "niloya_tutulma": {
        "title": "🆕YENİ BÖLÜM🆕 / 😎🌞 Güneş Tutulması 🌔🌛/ Niloya 2026", "channel": "Niloya", "whole": True,
        "tags": ["Niloya", "Niloya 2026", "güneş tutulması", "çizgi film", "müziksiz çizgi film"],
        "thumb_source": "E3gKU1opy70", "episodes": [("E3gKU1opy70", 0, 435)],
    },
    "paw_tr_dec29": {
        "title": "Paw Patrol Yavruları Oyun Oynuyor! (Tam Bölüm) | Paw Patrol Türkiye", "channel": "PAW Patrol Turkish", "whole": True,
        "tags": ["Paw Patrol", "Paw Patrol Türkçe", "çizgi film", "müziksiz çizgi film"],
        "thumb_source": "GFSZvAfFPjY", "episodes": [("GFSZvAfFPjY", 0, 656)],
    },
    # four of the five episodes of _-7-v5KIV18 no upload has (scripts/gecko_overlap.py, 2026-12-29); its
    # fifth, a birthday party (14:28-17:31), is left out
    "gecko_en_dec29": {
        "title": "Ice Cream Thief! 🍦🚨 Catch That Truck! | Gecko's Garage | Truck Cartoons For Kids",
        "channel": "Gecko's Garage",
        "tags": ["Gecko's Garage", "trucks for kids", "cartoon", "no music", "ice cream truck", "tractor", "fire truck"],
        "thumb_source": "_-7-v5KIV18",
        "episodes": [
            ("_-7-v5KIV18", 6.68, 189.96),      # Weasel drives off with Vicky the ice cream truck
            ("_-7-v5KIV18", 319.04, 502.16),    # hide and seek: Green ends up at Trevor's farm
            ("_-7-v5KIV18", 1477.08, 1657.64),  # compost for Trevor's vegetables
            ("_-7-v5KIV18", 1657.92, 1839.0),   # camping rules; Mr Weasel's car stuck in the bog
        ],
    },
    "gecko_dec24": {
        "title": "Otobüs Barry, Tamirci Gelincik ve Kurtarma Helikopteri 🚌🚁 | 🐸 Gecko'nun Garajı",
        "channel": "Gecko'nun Garajı",
        "tags": ["Gecko'nun Garajı", "çizgi film", "çocuklar için kamyonlar", "müziksiz çizgi film", "otobüs", "itfaiye"],
        "thumb_source": "XlIs_sU27eM",
        # (source, start s, end s)
        "episodes": [
            ("GhrP2zcAOdY", 138.20, 264.56),  # E3: Barry the bus is in a hurry and learns to breathe calmly
            ("wP4JDZibcpE", 9.32, 139.40),    # Weasel's machines put soap in Fiona's oil tank
            ("cvjJoXikah8", 6.68, 135.90),    # power cut at Kat's base; the old propellers become a wind turbine
            ("XlIs_sU27eM", 8.64, 135.20),    # the rescue helicopter pulls Tilly out of the mud
        ],
    },
}


def join(job: dict, out: Path) -> None:
    inputs, parts, labels = [], [], ""
    for k, (vid, a, b) in enumerate(job["episodes"]):
        inputs += ["-ss", str(a), "-t", f"{b - a:.3f}", "-i", str(SRC / f"video_{vid}.mp4")]
        parts.append(f"[{k}:v]scale=1920:1080,fps=25,setsar=1,format=yuv420p[v{k}]")
        parts.append(f"[{k}:a]aresample=44100,aformat=channel_layouts=stereo,afade=t=in:d=0.05,"
                     f"afade=t=out:st={b - a - 0.15:.3f}:d=0.15[a{k}]")
        labels += f"[v{k}][a{k}]"
    parts.append(f"{labels}concat=n={len(job['episodes'])}:v=1:a=1[v][a]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(parts), "-map", "[v]", "-map", "[a]",
                    "-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "19", "-b:v", "0",
                    "-c:a", "aac", "-b:a", "192k", str(out)], check=True)


def describe(job: dict) -> str:
    from yt_audio_filter.uploader import generate_seo_description

    ids = list(dict.fromkeys(vid for vid, _, _ in job["episodes"]))
    line = "📺 Original: https://youtube.com/watch?v="
    text = generate_seo_description(job["title"], "", job["channel"], ids[0])
    assert text.count(line + ids[0]) == 1
    return text.replace(line + ids[0], "\n".join(line + i for i in ids))


def render(name: str) -> None:
    from yt_audio_filter import pipeline

    joined = SRC / f"{name}.mp4"
    if JOBS[name].get("whole"):
        joined = SRC / f"video_{JOBS[name]['episodes'][0][0]}.mp4"
    else:
        join(JOBS[name], joined)
    print("RENDERED", pipeline.process_video(input_path=joined, output_path=ROOT / "output" / f"{name}_joined.mp4"))


def publish(name: str, playlist_id: str) -> None:
    from yt_audio_filter import uploader
    from yt_audio_filter.workflow_runner import load_state, save_state

    job, video = JOBS[name], ROOT / "output" / f"{name}_joined.mp4"
    ids = list(dict.fromkeys(vid for vid, _, _ in job["episodes"]))
    known = uploader.get_uploaded_source_ids(force_refresh=True)
    if any(i in known for i in ids):
        raise SystemExit(f"already on the channel: {[i for i in ids if i in known]}")
    vid = uploader.upload_with_explicit_metadata(video, job["title"], describe(job), job["tags"], "22", "public", playlist_id)
    print("UPLOADED", vid)
    uploader.apply_source_thumbnail(uploader.authenticate_youtube(), vid, job["thumb_source"], ROOT / "cache")
    state = load_state()
    for i in ids:
        state.add(i, "cartoon", f"joined: {name}", output_path=str(video), uploaded_video_id=vid)
    save_state(state)


if __name__ == "__main__":
    if "--upload" in sys.argv:
        publish(sys.argv[1], sys.argv[sys.argv.index("--upload") + 1])
    else:
        render(sys.argv[1])
