"""Upload a finished video from a metadata JSON, then set its thumbnail.

    python scripts/upload_from_metadata.py examples/metadata-surah-nuh-leaf-taleb.json
    python scripts/upload_from_metadata.py <json> --video path/to/file.mp4 --privacy private

The JSON holds: title, description, tags, category_id, privacy_status, and
optionally video, thumbnail and playlist_id (paths relative to the repo root).
--video / --thumbnail / --privacy override them. Runs on the machine that holds
the YouTube credentials (~/.yt-audio-filter/); nothing here uploads by itself.
Prints the video id and URL. The thumbnail is set after the upload; a failure
there is reported, not fatal (YouTube rate-limits thumbnails per channel).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from yt_audio_filter.uploader import authenticate_youtube, set_thumbnail, upload_with_explicit_metadata  # noqa: E402


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("metadata", type=Path)
    ap.add_argument("--video", type=Path)
    ap.add_argument("--thumbnail", type=Path)
    ap.add_argument("--privacy", choices=["public", "unlisted", "private"])
    a = ap.parse_args(argv)
    m = json.loads(a.metadata.read_text(encoding="utf-8"))
    video = a.video or (ROOT / m["video"] if m.get("video") else None)
    if video is None or not Path(video).exists():
        print(f"video not found: {video} (pass --video)", file=sys.stderr)
        return 2
    thumb = a.thumbnail or (ROOT / m["thumbnail"] if m.get("thumbnail") else None)
    privacy = a.privacy or m.get("privacy_status", "private")
    title = m["title"]
    print(f"uploading {video} as {privacy!r}: {title}")
    vid = upload_with_explicit_metadata(Path(video), title, m["description"], m.get("tags", []),
                                        str(m.get("category_id", "22")), privacy, m.get("playlist_id"))
    print(f"video id: {vid}\nhttps://youtube.com/watch?v={vid}")
    if thumb:
        if Path(thumb).exists():
            ok = set_thumbnail(authenticate_youtube(), vid, Path(thumb))
            print("thumbnail set" if ok else "thumbnail NOT set (rate limit or permissions): set it in YouTube Studio")
        else:
            print(f"thumbnail not found: {thumb}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
