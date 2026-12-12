"""Upload a cut cartoon render (``output/full_<id>_cut.mp4`` from
render_cut_cartoon.py) with the same metadata path the workflow uses, then
record it in the workflow state.

    python scripts/upload_cut.py <source-id> <playlist-id> "<request note>"

Refuses if the source is already on the channel (``get_uploaded_source_ids``
reads the ``Original:`` line back from every upload), so a rerun after a
half-finished batch cannot publish twice. Uploads public, with the source's own
thumbnail (``upload_to_youtube`` sets it).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from yt_audio_filter.uploader import get_uploaded_source_ids, upload_to_youtube  # noqa: E402
from yt_audio_filter.workflow_runner import load_state, save_state  # noqa: E402
from yt_audio_filter.youtube import download_video_with_metadata  # noqa: E402


def main(argv: list[str]) -> int:
    source_id, playlist_id, note = argv[0], argv[1], argv[2] if len(argv) > 2 else "cut upload"
    video = ROOT / "output" / f"full_{source_id}_cut.mp4"
    if not video.exists():
        print(f"not found: {video}", file=sys.stderr)
        return 2
    if source_id in get_uploaded_source_ids(force_refresh=True):
        print(f"{source_id} is already on the channel: not uploading again", file=sys.stderr)
        return 3
    meta = download_video_with_metadata(f"https://www.youtube.com/watch?v={source_id}", ROOT / "cache")
    print("title:", meta.title)
    vid = upload_to_youtube(video, meta, privacy="public", playlist_id=playlist_id)
    print("UPLOADED", vid)
    state = load_state()
    state.add(source_id, "cartoon", note, output_path=str(video), uploaded_video_id=vid)
    save_state(state)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
