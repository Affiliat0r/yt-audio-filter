"""Fetch lightweight YouTube metadata (title, channel, description, tags) without downloading."""

from dataclasses import dataclass, field
from typing import List, Optional

from .exceptions import YouTubeDownloadError
from .logger import get_logger
from .youtube import ensure_ytdlp_available, validate_youtube_url

logger = get_logger()


@dataclass
class YouTubeMetadata:
    video_id: str
    title: str
    channel: str
    uploader: str
    description: str = ""
    tags: List[str] = field(default_factory=list)
    duration: int = 0


#: yt-dlp's default clients first, the pinned cascade behind them (as in
#: ``youtube.YTDLP_CLIENT_ATTEMPTS``). The pinned list alone failed on every
#: Niloya video (2026-12-12): the owner blocks embedded playback, so the
#: ``*_embedded`` clients answer "blocked it from display on this website", and
#: an upload went out titled with the cache file's name.
METADATA_CLIENT_ATTEMPTS = (None, ("tv_embedded", "ios", "web_embedded", "android"))


def fetch_yt_metadata(url: str) -> YouTubeMetadata:
    """Fetch a YouTube video's metadata without downloading the media."""
    ensure_ytdlp_available()
    validate_youtube_url(url)

    import yt_dlp

    info = None
    errors = []
    for clients in METADATA_CLIENT_ATTEMPTS:
        extractor_args = {
            # Neutralize bgutil script mode's slow Deno cold-start (see
            # youtube.download_stream for the same guard).
            "youtubepot-bgutilscript": {"script_path": ["__disabled__"]},
        }
        if clients:
            extractor_args["youtube"] = {"player_client": list(clients)}
        ydl_opts = {"quiet": True, "no_warnings": True, "skip_download": True, "extractor_args": extractor_args}
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
            if info:
                break
            errors.append(f"{clients or 'default'}: no info")
        except Exception as e:  # noqa: BLE001 - every failure moves on to the next client set
            errors.append(f"{clients or 'default'}: {e}")
    if not info:
        raise YouTubeDownloadError(f"Failed to fetch metadata for {url}: " + " | ".join(errors))

    return YouTubeMetadata(
        video_id=info.get("id", "unknown"),
        title=info.get("title") or "",
        channel=info.get("channel") or info.get("uploader") or "",
        uploader=info.get("uploader") or "",
        description=info.get("description") or "",
        tags=info.get("tags") or [],
        duration=int(info.get("duration") or 0),
    )
