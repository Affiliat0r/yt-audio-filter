"""YouTube upload integration using google-api-python-client or youtubeuploader binary."""

import json
import os
import socket
import pickle
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, List, Optional, TYPE_CHECKING

from .exceptions import PrerequisiteError, YTAudioFilterError
from .logger import get_logger

if TYPE_CHECKING:
    from .youtube import VideoMetadata

logger = get_logger()

# OAuth2 credentials file location
CREDENTIALS_DIR = Path.home() / ".yt-audio-filter"
CLIENT_SECRETS_FILE = CREDENTIALS_DIR / "client_secrets.json"
OAUTH_TOKEN_FILE = CREDENTIALS_DIR / "oauth_token.pickle"

#: Scopes every upload path asks for. Module-level because the Studio needs the
#: identical list when it builds Google's consent URL (mirrored in
#: ``YOUTUBE_OAUTH_SCOPES`` in ``web/lib/types.ts``) — a mismatch here silently
#: produces credentials that fail the subset check below on the next run.
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",  # Allows editing video metadata
]

# youtubeuploader binary support
YOUTUBEUPLOADER_TOKEN_FILE = CREDENTIALS_DIR / "request.token"


class YouTubeUploadError(YTAudioFilterError):
    """YouTube upload failures."""

    pass


# SEO keywords for musicless/no background music content
SEO_KEYWORDS = [
    "no background music",
    "musicless",
    "no music",
    "vocals only",
    "speech only",
    "no bgm",
    "music removed",
    "background music removed",
    "clean audio",
    "voice only",
    "talking only",
    "no soundtrack",
]


#: YouTube's hard limit. A longer title is rejected outright, which would waste
#: an entire render — so trimming happens before the request, not at the API.
MAX_TITLE_LENGTH = 100


def resolve_upload_title(
    source_title: str,
    *,
    explicit: Optional[str] = None,
    fallback: str = "Untitled",
) -> str:
    """The title to publish under: the source video's own, by default.

    Earlier versions minted a "transformative" title from keywords scraped out
    of the original (``"Music Removed - word word word"``). People search for
    the name the episode actually has, so the original is what gets published;
    the description still records where it came from.

    Note this makes the upload look more like the source to Content ID than a
    reworded title does. That is a deliberate trade for discoverability.
    """
    title = (explicit if explicit is not None else source_title) or ""
    # YouTube rejects these two characters outright.
    title = title.replace("<", "").replace(">", "")
    title = " ".join(title.split())
    if not title:
        title = " ".join(str(fallback).split()) or "Untitled"

    if len(title) <= MAX_TITLE_LENGTH:
        return title

    # Trim on a word boundary where possible; the ellipsis makes it obvious the
    # title was shortened rather than mysteriously cut.
    cut = title[: MAX_TITLE_LENGTH - 1]
    spaced = cut.rsplit(" ", 1)[0]
    if len(spaced) >= MAX_TITLE_LENGTH // 2:
        cut = spaced
    return cut.rstrip() + "…"


def generate_seo_title(original_title: str) -> str:
    """
    Generate a transformative title for musicless video.

    Args:
        original_title: Original video title

    Returns:
        Transformative title with extracted keywords
    """
    # Extract keywords from original title (remove common filler words)
    import re
    
    # Remove special characters, emojis, and extra whitespace
    cleaned = re.sub(r'[^\w\s]', ' ', original_title)
    words = cleaned.split()
    
    # Common filler words to remove (Turkish and English)
    filler_words = {
        'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
        'of', 'with', 'by', 'from', 'is', 'are', 'was', 'were', 'be', 'been',
        'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
        'could', 'should', 'may', 'might', 'must', 'shall', 'can', 'this',
        'that', 'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they',
        've', 'bir', 'bu', 'su', 'ile', 'icin', 'için', 'da', 'de', 'mi',
        've', 'ama', 'ile', 'den', 'dan', 'en', 'çok', 'cok', 'daha',
    }
    
    # Keep meaningful words (longer than 2 chars and not filler)
    keywords = [w for w in words if len(w) > 2 and w.lower() not in filler_words]
    
    # Take top keywords, limit to ~5-6 for readability
    keywords = keywords[:6]
    
    if keywords:
        keyword_str = ' '.join(keywords)
    else:
        # Fallback if no keywords extracted
        keyword_str = original_title[:30]
    
    # Format: "🔇 Music Removed - keyword1 keyword2 keyword3"
    prefix = "🔇 Music Removed - "
    max_len = 100 - len(prefix)
    
    if len(keyword_str) > max_len:
        keyword_str = keyword_str[:max_len - 3] + "..."
    
    return f"{prefix}{keyword_str}"


def generate_seo_description(
    original_title: str,
    original_description: str,
    original_channel: str,
    original_video_id: str,
) -> str:
    """
    Generate a description for musicless video.

    Creates description focused on accessibility benefits.

    Args:
        original_title: Original video title
        original_description: Original video description
        original_channel: Original channel name
        original_video_id: Original YouTube video ID

    Returns:
        Description with attribution
    """
    # Create description focused on accessibility purpose
    description = f"""🔇 Background Music Removed

Audio processed with AI to remove background music. Speech, dialogue, and sound effects preserved.

Great for:
• Sensory-sensitive viewers
• Dialogue-focused watching
• Reduced audio distractions

📺 From: {original_channel}
📺 Original: https://youtube.com/watch?v={original_video_id}

#NoBackgroundMusic #Musicless #AccessibleContent #SensoryFriendly #NoMusic"""

    return description


def sanitize_youtube_tag(tag: str) -> Optional[str]:
    """
    Sanitize a single tag for YouTube requirements.
    
    YouTube tag rules:
    - No < or > characters
    - Max 30 characters per tag
    - No leading/trailing whitespace
    - Cannot be empty
    - Only alphanumeric, spaces, and basic punctuation
    
    Args:
        tag: Raw tag string
        
    Returns:
        Sanitized tag or None if invalid
    """
    import re
    import unicodedata
    
    if not tag or not isinstance(tag, str):
        return None
    
    # Normalize unicode characters (e.g., combining characters)
    tag = unicodedata.normalize('NFC', tag)
    
    # Strip whitespace
    tag = tag.strip()
    
    # Remove < and > characters (YouTube rejects these)
    tag = re.sub(r'[<>]', '', tag)
    
    # Remove other potentially problematic characters
    tag = re.sub(r'[\x00-\x1f\x7f]', '', tag)  # Control characters
    
    # Remove hashtags (YouTube doesn't allow # in tags)
    tag = tag.replace('#', '')
    
    # Remove quotes and other problematic punctuation
    tag = re.sub(r'["\'\[\]{}|\\^`~]', '', tag)
    
    # Remove zero-width characters and other invisible unicode
    tag = re.sub(r'[\u200b-\u200f\u2028-\u202f\u205f-\u206f\ufeff]', '', tag)
    
    # Collapse multiple spaces
    tag = re.sub(r'\s+', ' ', tag).strip()
    
    # Check if still valid after cleaning
    if not tag or len(tag) < 2:
        return None
    
    # Truncate to max 30 characters (YouTube limit per tag)
    if len(tag) > 30:
        tag = tag[:30].strip()
    
    return tag


def generate_seo_tags(original_tags: List[str]) -> List[str]:
    """
    Generate SEO-optimized tags combining original tags with musicless keywords.

    Args:
        original_tags: Original video tags

    Returns:
        Combined and optimized tag list
    """
    # Start with musicless-specific tags (high priority) - these are safe ASCII
    tags = SEO_KEYWORDS.copy()
    total_chars = sum(len(t) for t in tags)
    MAX_TOTAL_CHARS = 450  # YouTube limit is 500, leave buffer

    # Add original tags (limited to avoid YouTube's 500 char tag limit)
    # Skip original tags entirely for now as they often cause "invalid keywords" errors
    # YouTube API is very strict about what characters it accepts in tags
    # Original tags often have unicode/special chars that work in Studio but not API
    
    # Uncomment below to try adding original tags (may cause issues):
    # for tag in original_tags:
    #     sanitized = sanitize_youtube_tag(tag)
    #     if sanitized and total_chars + len(sanitized) <= MAX_TOTAL_CHARS:
    #         if sanitized.lower() not in [t.lower() for t in tags]:
    #             tags.append(sanitized)
    #             total_chars += len(sanitized)

    final_tags = tags[:30]  # YouTube allows max 30 tags
    
    # Log final tags for debugging
    total_len = sum(len(t) for t in final_tags)
    logger.debug(f"Final tags for upload ({len(final_tags)} tags, {total_len} chars): {final_tags}")
    
    return final_tags


def check_upload_dependencies() -> bool:
    """
    Check if YouTube upload dependencies are installed.

    Returns:
        True if all dependencies are available
    """
    try:
        import google.oauth2.credentials
        import google_auth_oauthlib.flow
        import googleapiclient.discovery
        import googleapiclient.http

        return True
    except ImportError:
        return False


def ensure_upload_dependencies() -> None:
    """
    Ensure YouTube upload dependencies are installed.

    Raises:
        PrerequisiteError: If dependencies are not installed
    """
    if not check_upload_dependencies():
        raise PrerequisiteError(
            "YouTube upload dependencies not installed",
            "Install with: pip install google-api-python-client google-auth-oauthlib",
        )


def check_credentials_configured() -> bool:
    """
    Check if OAuth2 credentials are configured.

    Returns:
        True if client_secrets.json exists
    """
    return CLIENT_SECRETS_FILE.exists()


def find_youtubeuploader_binary() -> Optional[Path]:
    """
    Find youtubeuploader binary in common locations.

    Returns:
        Path to binary if found, None otherwise
    """
    import shutil
    import sys

    # Determine binary names based on platform
    if sys.platform == "win32":
        binary_names = ["youtubeuploader.exe"]
    else:
        binary_names = ["youtubeuploader"]

    # Check common locations
    base_locations = [
        # In the package directory (where cli.py lives)
        Path(__file__).parent.parent.parent,
        # In project root
        Path.cwd(),
        # In credentials directory
        CREDENTIALS_DIR,
    ]

    for base in base_locations:
        for name in binary_names:
            loc = base / name
            if loc.exists():
                return loc

    # Also check system PATH
    for name in binary_names:
        found = shutil.which(name)
        if found:
            return Path(found)

    return None


def upload_with_youtubeuploader(
    video_path: Path,
    title: str,
    description: str = "",
    tags: Optional[List[str]] = None,
    privacy: str = "unlisted",
    secrets_file: Optional[Path] = None,
    token_file: Optional[Path] = None,
) -> str:
    """
    Upload video using youtubeuploader binary.

    Args:
        video_path: Path to video file
        title: Video title
        description: Video description
        tags: List of tags
        privacy: Privacy setting
        secrets_file: Path to client_secrets.json
        token_file: Path to token cache file

    Returns:
        YouTube video ID

    Raises:
        YouTubeUploadError: If upload fails
    """
    binary = find_youtubeuploader_binary()
    if not binary:
        raise YouTubeUploadError(
            "youtubeuploader binary not found",
            "Download from https://github.com/porjo/youtubeuploader/releases",
        )

    secrets = secrets_file or CLIENT_SECRETS_FILE
    token = token_file or YOUTUBEUPLOADER_TOKEN_FILE

    if not secrets.exists():
        raise YouTubeUploadError(
            "YouTube API not configured",
            f"Place client_secrets.json at {secrets}",
        )

    cmd = [
        str(binary),
        "-filename", str(video_path),
        "-title", title,
        "-description", description,
        "-privacy", privacy,
        "-secrets", str(secrets),
        "-cache", str(token),
    ]

    # Add tags if provided
    if tags:
        cmd.extend(["-tags", ",".join(tags)])

    logger.info(f"Uploading with youtubeuploader: {title}")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=1800,  # 30 min timeout for large videos
        )

        if result.returncode != 0:
            raise YouTubeUploadError(
                f"youtubeuploader failed: {result.stderr}"
            )

        # Parse video ID from output
        output = result.stdout + result.stderr
        for line in output.split("\n"):
            if "Video ID:" in line:
                video_id = line.split("Video ID:")[-1].strip()
                logger.info(f"Upload complete! Video ID: {video_id}")
                return video_id

        raise YouTubeUploadError("Could not parse video ID from output")

    except subprocess.TimeoutExpired:
        raise YouTubeUploadError("Upload timed out (30 min limit)")
    except Exception as e:
        if isinstance(e, YouTubeUploadError):
            raise
        raise YouTubeUploadError(f"Upload failed: {e}")


def setup_credentials_guide() -> str:
    """
    Return instructions for setting up YouTube API credentials.

    Returns:
        String with setup instructions
    """
    return f"""
YouTube API Setup Required
==========================

1. Go to https://console.cloud.google.com/
2. Create a new project (or select existing)
3. Enable "YouTube Data API v3":
   - Go to "APIs & Services" > "Library"
   - Search for "YouTube Data API v3"
   - Click "Enable"

4. Create OAuth 2.0 credentials:
   - Go to "APIs & Services" > "Credentials"
   - Click "Create Credentials" > "OAuth client ID"
   - Application type: "Desktop app"
   - Download the JSON file

5. Save the JSON file as:
   {CLIENT_SECRETS_FILE}

6. Run the upload command again - a browser will open for authentication.

Note: First-time setup requires one-time browser authentication.
After that, uploads work automatically.
"""


#: Set by the worker (see worker/worker.py). When true, authentication may
#: never open a browser — it fails with instructions instead.
NONINTERACTIVE_ENV = "YT_UPLOAD_NONINTERACTIVE"


def _noninteractive() -> bool:
    """True when no human can answer a sign-in prompt on this machine."""
    return os.environ.get(NONINTERACTIVE_ENV, "").strip().lower() not in ("", "0", "false")


#: Optional escape hatch from "this machine cannot show a browser".
#:
#: Set by the worker (``worker/remote_auth.py``) to a zero-argument callable
#: returning fresh ``Credentials``, or ``None`` when remote authorisation is not
#: configured. It exists as a module-level hook rather than a parameter because
#: ``authenticate_youtube`` is reached from half a dozen call sites — the two
#: upload helpers here, ``list_playlists``, ``create_playlist``,
#: ``get_uploaded_source_ids``, and ``overlay_pipeline.upload_rendered`` — none
#: of which have any business knowing about the Studio. Threading a callable
#: through all of them would push worker concepts into every signature; this
#: keeps ``src/`` free of any dependency on ``worker/``, which supplies the
#: implementation and owns the direction of the import.
REMOTE_AUTH_HANDLER: Optional[Callable[[], Any]] = None


def set_remote_auth_handler(
    handler: Optional[Callable[[], Any]],
) -> Optional[Callable[[], Any]]:
    """Install (or clear) the remote-auth hook; returns the previous one.

    Returning the previous handler is what lets the worker scope it to a single
    job with a context manager, so progress lands on the job the user is
    actually watching.
    """
    global REMOTE_AUTH_HANDLER
    previous = REMOTE_AUTH_HANDLER
    REMOTE_AUTH_HANDLER = handler
    return previous


def _try_remote_auth():
    """Ask the injected handler for credentials. ``None`` if it cannot help.

    Never raises: a remote flow that is unconfigured, declined, or timed out
    must leave the caller free to fall back to the existing error message,
    which tells the user exactly what to do at the machine itself.
    """
    handler = REMOTE_AUTH_HANDLER
    if handler is None:
        return None
    try:
        return handler()
    except Exception as exc:  # noqa: BLE001 - falls back to the clear error
        logger.warning("Remote YouTube authorisation failed: %s", exc)
        return None


def _persist_credentials(credentials) -> None:
    """Pickle credentials to :data:`OAUTH_TOKEN_FILE`.

    One helper for all three acquisition paths (silent refresh, local browser
    consent, remote consent) so every future run loads the same shape.
    """
    OAUTH_TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OAUTH_TOKEN_FILE, "wb") as token:
        pickle.dump(credentials, token)


def authenticate_youtube():
    """
    Authenticate with YouTube API using OAuth2.

    Returns:
        Authenticated YouTube API service object

    Raises:
        YouTubeUploadError: If authentication fails
    """
    ensure_upload_dependencies()

    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    credentials = None

    # Load saved credentials if they exist
    if OAUTH_TOKEN_FILE.exists():
        try:
            with open(OAUTH_TOKEN_FILE, "rb") as token:
                credentials = pickle.load(token)
                # Check if credentials have all required scopes
                if credentials and hasattr(credentials, "scopes"):
                    required_scopes = set(SCOPES)
                    current_scopes = set(credentials.scopes or [])
                    if not required_scopes.issubset(current_scopes):
                        logger.info("Credentials missing required scopes, re-authenticating...")
                        credentials = None
        except Exception as e:
            logger.debug(f"Failed to load saved credentials: {e}")

    # An expired access token is the normal case, not a re-auth case: Google's
    # access tokens last about an hour while the refresh token lasts months.
    # Refreshing is silent and headless, which matters because the worker runs
    # unattended — falling straight through to run_local_server() pops a
    # browser consent window on the worker's machine, which may be nowhere
    # near whoever pressed Upload.
    if credentials and not credentials.valid and getattr(credentials, "refresh_token", None):
        try:
            from google.auth.transport.requests import Request

            credentials.refresh(Request())
            _persist_credentials(credentials)
            logger.info("YouTube credentials refreshed silently")
        except Exception as e:
            # Refresh tokens do die — revoked access, password change, or an
            # OAuth app still in Testing mode (those expire after 7 days).
            # Interactive consent is the only way back from that.
            logger.info(f"Could not refresh YouTube credentials ({e}); re-authenticating")
            credentials = None

    # If still no valid credentials, authenticate interactively
    if not credentials or not credentials.valid:
        # `run_local_server` opens a browser and then blocks forever waiting for
        # a redirect. On an unattended worker that is the worst possible
        # outcome: nobody is sitting at that machine to click Allow, the job
        # never finishes, and because the worker runs one job at a time the
        # whole queue stops behind it. Failing fast is strictly better — the
        # user sees why, and the machine keeps working.
        if _noninteractive():
            # ...unless somebody can consent from wherever they *are*. The
            # remote flow relays only an authorisation code through the Studio;
            # the PKCE verifier and the client secret never leave this machine,
            # so the relay cannot redeem what it carries. Tried first because a
            # machine set up purely for remote auth has no desktop
            # client_secrets.json to check for.
            remote = _try_remote_auth()
            if remote is not None:
                credentials = remote
                _persist_credentials(credentials)
                logger.info("YouTube authorised remotely via the Studio")
            elif not check_credentials_configured():
                raise YouTubeUploadError(
                    "YouTube API not configured", setup_credentials_guide()
                )
            else:
                raise YouTubeUploadError(
                    f"{socket.gethostname()} needs to be re-authorised with YouTube",
                    "Its saved credentials could not be refreshed, and this machine "
                    "cannot show a sign-in window. On that machine, run:\n"
                    "    .venv\\Scripts\\python -c \"from yt_audio_filter.uploader "
                    'import authenticate_youtube; authenticate_youtube()"\n'
                    "then queue the upload again. Nothing was uploaded.",
                )
        else:
            if not check_credentials_configured():
                raise YouTubeUploadError(
                    "YouTube API not configured", setup_credentials_guide()
                )

            try:
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(CLIENT_SECRETS_FILE), SCOPES
                )
                credentials = flow.run_local_server(port=0)

                # Save credentials for next time
                _persist_credentials(credentials)
                logger.info("YouTube authentication successful - credentials saved")

            except Exception as e:
                raise YouTubeUploadError(f"YouTube authentication failed: {e}")

    return build("youtube", "v3", credentials=credentials)


#: Thumbnail sizes on YouTube's CDN, largest first. ``maxresdefault`` is
#: 1280x720 and ``hqdefault`` is 480x360, so the order is the difference
#: between republishing the original's picture and republishing a soft copy of
#: it. Not every video has every size - older uploads often lack maxres.
THUMBNAIL_PREFERENCE = ("maxresdefault", "sddefault", "hqdefault")

#: The API rejects anything larger, and finding that out at upload time wastes
#: the round trip.
MAX_THUMBNAIL_BYTES = 2 * 1024 * 1024


def fetch_source_thumbnail(
    source_video_id: str,
    dest_dir: Path,
    opener=None,
    timeout: int = 20,
) -> Optional[Path]:
    """Download the best available thumbnail for a source video.

    Taken from YouTube's thumbnail CDN rather than derived from the video file,
    so what comes back is the picture the original channel chose.

    Returns None when nothing usable is available. That is a normal outcome,
    not an error: the caller then leaves YouTube's auto-generated thumbnail in
    place, which is what would have happened anyway.
    """
    from urllib.request import urlopen

    open_url = opener or urlopen
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    for name in THUMBNAIL_PREFERENCE:
        url = f"https://i.ytimg.com/vi/{source_video_id}/{name}.jpg"
        try:
            with open_url(url, timeout=timeout) as response:
                data = response.read()
        except Exception as exc:  # noqa: BLE001 - a missing size is expected
            logger.debug(f"No {name} for {source_video_id}: {exc}")
            continue
        # YouTube answers 200 with an empty body for some absent sizes rather
        # than 404, so length is the real test.
        if not data:
            logger.debug(f"{name} for {source_video_id} came back empty")
            continue
        if len(data) > MAX_THUMBNAIL_BYTES:
            logger.debug(f"{name} for {source_video_id} is over the 2 MB limit")
            continue
        path = dest_dir / f"thumb_{source_video_id}.jpg"
        path.write_bytes(data)
        logger.info(f"Fetched {name} thumbnail for {source_video_id} ({len(data) / 1024:.0f} KB)")
        return path

    logger.info(f"No usable thumbnail found for {source_video_id}")
    return None


def set_thumbnail(youtube, video_id: str, image_path: Path, strict: bool = False) -> bool:
    """Set a custom thumbnail on a published video. True when it took.

    Non-raising by default. On the upload path this runs after the video is
    already public, so a failure is cosmetic and must not be allowed to look
    like a failed upload. Two causes account for nearly all of them:

    * **403** - the channel is not verified for custom thumbnails.
    * **429 uploadRateLimitExceeded** - YouTube caps how many thumbnails a
      channel may set in a short window. Around ten in a row is enough to hit
      it. This one is temporary and worth retrying, which is why ``strict``
      exists: a batch caller needs to tell it apart from a permanent refusal.
    """
    image_path = Path(image_path)
    if not image_path.exists() or image_path.stat().st_size == 0:
        logger.warning(f"No thumbnail image to set for {video_id}")
        if strict:
            raise YouTubeUploadError(f"No thumbnail image to set for {video_id}")
        return False
    try:
        from googleapiclient.http import MediaFileUpload

        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(str(image_path), mimetype="image/jpeg"),
        ).execute()
        logger.info(f"Thumbnail set on {video_id}")
        return True
    except Exception as exc:  # noqa: BLE001 - see docstring
        if strict:
            raise
        logger.warning(
            f"Could not set the thumbnail on {video_id}: {exc}. "
            "A 403 here usually means the channel is not verified for custom "
            "thumbnails; a 429 means too many were set too quickly."
        )
        return False


def apply_source_thumbnail(
    youtube,
    uploaded_video_id: str,
    source_video_id: str,
    cache_dir: Path,
    strict: bool = False,
) -> bool:
    """Give a published video the same thumbnail as the source it came from.

    Fetch then set, with every failure swallowed: an upload that has already
    succeeded must not be undone by a missing JPEG.
    """
    try:
        image = fetch_source_thumbnail(source_video_id, Path(cache_dir))
        if image is None:
            return False
        return set_thumbnail(youtube, uploaded_video_id, image, strict=strict)
    except Exception as exc:  # noqa: BLE001 - see docstring
        if strict:
            raise
        logger.warning(f"Could not carry the thumbnail across to {uploaded_video_id}: {exc}")
        return False


def is_stub_metadata(meta: "VideoMetadata") -> bool:
    """True for the filename stand-in ``download_video_with_metadata`` returns
    when the metadata lookup failed: no channel, and a title that is just the
    cache file's name."""
    stem = Path(meta.file_path).stem if getattr(meta, "file_path", None) else None
    return (meta.channel or "Unknown") == "Unknown" and (not meta.title or meta.title == stem)


def upload_to_youtube(
    video_path: Path,
    original_metadata: Optional["VideoMetadata"] = None,
    privacy: str = "unlisted",
    playlist_id: Optional[str] = None,
) -> str:
    """
    Upload a video to YouTube with SEO-optimized metadata.

    Tries Python google-api-python-client first, falls back to youtubeuploader binary
    if that fails (e.g., due to network/firewall issues).

    Args:
        video_path: Path to the video file
        original_metadata: Original video metadata for SEO optimization
        privacy: Privacy setting (public, unlisted, private)
        playlist_id: Optional playlist ID to add video to

    Returns:
        YouTube video ID of uploaded video

    Raises:
        YouTubeUploadError: If upload fails
    """
    if not video_path.exists():
        raise YouTubeUploadError(f"Video file not found: {video_path}")

    # Generate SEO-optimized metadata
    if original_metadata and is_stub_metadata(original_metadata):
        # download_video_with_metadata falls back to the file name when the
        # metadata lookup fails; publishing that put "full_<id>" on the channel
        # as a title, with "From: Unknown" (2026-12-12). Stop instead.
        raise YouTubeUploadError(
            f"Not uploading {video_path.name}: the source's metadata could not be fetched "
            f"(title {original_metadata.title!r}, channel {original_metadata.channel!r})"
        )
    if original_metadata:
        title = resolve_upload_title(original_metadata.title, fallback=video_path.stem)
        description = generate_seo_description(
            original_title=original_metadata.title,
            original_description=original_metadata.description,
            original_channel=original_metadata.channel,
            original_video_id=original_metadata.video_id,
        )
        tags = generate_seo_tags(original_metadata.tags)
        logger.info(f"Using SEO-optimized metadata from original video")
    else:
        # Fallback for local files without metadata
        title = f"{video_path.stem} [No Background Music]"
        description = """🔇 Background Music Removed

This video has been processed to remove background music while preserving speech and vocals clearly.

🛠️ Processed with YT Audio Filter (AI-powered background music removal using Demucs)
"""
        tags = SEO_KEYWORDS.copy()

    # Try youtubeuploader binary first (more reliable on some networks)
    binary = find_youtubeuploader_binary()
    if binary and YOUTUBEUPLOADER_TOKEN_FILE.exists():
        logger.info("Using youtubeuploader binary for upload")
        try:
            return upload_with_youtubeuploader(
                video_path=video_path,
                title=title,
                description=description,
                tags=tags,
                privacy=privacy,
            )
        except Exception as e:
            logger.warning(f"youtubeuploader failed: {e}, trying Python API")

    # Fall back to Python API
    if not check_upload_dependencies():
        # If no Python deps and binary failed, give clear error
        if binary:
            raise YouTubeUploadError(
                "Upload failed with youtubeuploader binary",
                "Check network connection or re-authenticate",
            )
        raise PrerequisiteError(
            "YouTube upload dependencies not installed",
            "Install with: pip install google-api-python-client google-auth-oauthlib",
        )

    from googleapiclient.http import MediaFileUpload

    logger.info(f"Uploading to YouTube: {title}")
    logger.debug(f"Upload tags ({len(tags)}): {tags}")

    try:
        youtube = authenticate_youtube()

        # Video metadata with SEO optimization
        body = {
            "snippet": {
                "title": title,
                "description": description,
                "tags": tags,
                "categoryId": "22",  # People & Blogs
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": False,
            },
        }

        # Upload the video
        media = MediaFileUpload(
            str(video_path),
            mimetype="video/mp4",
            resumable=True,
            chunksize=1024 * 1024,  # 1MB chunks
        )

        request = youtube.videos().insert(
            part="snippet,status", body=body, media_body=media
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                progress = int(status.progress() * 100)
                logger.info(f"Upload progress: {progress}%")

        video_id = response["id"]
        logger.info(f"Upload complete! Video ID: {video_id}")
        logger.info(f"Video URL: https://youtube.com/watch?v={video_id}")

        # Republish the source's own thumbnail. Without this YouTube picks a
        # frame from the middle of the video, which for a cartoon is usually an
        # unreadable smear of motion. Swallowed on failure for the same reason
        # as the playlist add below: the video is already public.
        if original_metadata and getattr(original_metadata, "video_id", ""):
            try:
                apply_source_thumbnail(
                    youtube,
                    video_id,
                    original_metadata.video_id,
                    Path(video_path).parent,
                )
            except Exception as e:  # noqa: BLE001 - cosmetic, never fatal
                logger.warning("Upload succeeded but thumbnail failed: %s", e)

        # Add to playlist if specified. Failures here MUST NOT roll back the
        # upload — log and continue.
        if playlist_id:
            try:
                add_to_playlist(youtube, video_id, playlist_id)
            except Exception as e:
                logger.warning("Upload succeeded but playlist add failed: %s", e)

        return video_id

    except Exception as e:
        if isinstance(e, YouTubeUploadError):
            raise
        # If Python API fails, try binary as last resort
        if binary:
            logger.warning(f"Python API failed: {e}, trying youtubeuploader binary")
            return upload_with_youtubeuploader(
                video_path=video_path,
                title=title,
                description=description,
                tags=tags,
                privacy=privacy,
            )
        raise YouTubeUploadError(f"Upload failed: {e}")


def upload_with_explicit_metadata(
    video_path: Path,
    title: str,
    description: str,
    tags: List[str],
    category_id: str = "22",
    privacy: str = "private",
    playlist_id: Optional[str] = None,
) -> str:
    """Upload a video to YouTube using caller-supplied metadata.

    Unlike `upload_to_youtube`, this does not auto-generate SEO metadata — the
    caller provides exactly what will be sent. Prefers the `youtubeuploader`
    binary if available (handles some network conditions better), then falls
    back to the Python API.
    """
    # Validate title BEFORE the API roundtrip. YouTube's
    # ``invalidTitle`` 400 is opaque — surfaces what the user actually
    # tried to upload so they can shorten the metadata template or pick
    # fewer surahs without staring at a stack trace.
    stripped = (title or "").strip()
    if not stripped:
        raise YouTubeUploadError(
            "Cannot upload with an empty title",
            "YouTube rejects videos with no snippet.title; check the "
            "metadata JSON's title template.",
        )
    if len(title) > 100:
        raise YouTubeUploadError(
            f"Title is {len(title)} chars; YouTube's limit is 100",
            f"Shorten the metadata template or pick fewer surahs.\n"
            f"Title was: {title!r}",
        )
    if "<" in title or ">" in title:
        raise YouTubeUploadError(
            "YouTube rejects '<' or '>' in titles",
            f"Title was: {title!r}",
        )

    if not video_path.exists():
        raise YouTubeUploadError(f"Video file not found: {video_path}")

    binary = find_youtubeuploader_binary()
    if binary and YOUTUBEUPLOADER_TOKEN_FILE.exists():
        logger.info("Using youtubeuploader binary for upload")
        try:
            return upload_with_youtubeuploader(
                video_path=video_path,
                title=title,
                description=description,
                tags=tags,
                privacy=privacy,
            )
        except Exception as e:
            logger.warning(f"youtubeuploader failed: {e}, trying Python API")

    if not check_upload_dependencies():
        if binary:
            raise YouTubeUploadError(
                "Upload failed with youtubeuploader binary",
                "Check network connection or re-authenticate",
            )
        raise PrerequisiteError(
            "YouTube upload dependencies not installed",
            "Install with: pip install google-api-python-client google-auth-oauthlib",
        )

    from googleapiclient.http import MediaFileUpload

    logger.info(f"Uploading to YouTube: {title}")

    try:
        youtube = authenticate_youtube()

        body = {
            "snippet": {
                "title": title,
                "description": description,
                "tags": tags,
                "categoryId": category_id,
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": False,
            },
        }

        media = MediaFileUpload(
            str(video_path),
            mimetype="video/mp4",
            resumable=True,
            chunksize=1024 * 1024,
        )

        request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                progress = int(status.progress() * 100)
                logger.info(f"Upload progress: {progress}%")

        video_id = response["id"]
        logger.info(f"Upload complete! Video ID: {video_id}")
        logger.info(f"Video URL: https://youtube.com/watch?v={video_id}")

        # Add to playlist if specified. Failures here MUST NOT roll back the
        # upload — log and continue.
        if playlist_id:
            try:
                add_to_playlist(youtube, video_id, playlist_id)
            except Exception as e:
                logger.warning("Upload succeeded but playlist add failed: %s", e)

        return video_id

    except Exception as e:
        if isinstance(e, YouTubeUploadError):
            raise
        if binary:
            logger.warning(f"Python API failed: {e}, trying youtubeuploader binary")
            return upload_with_youtubeuploader(
                video_path=video_path,
                title=title,
                description=description,
                tags=tags,
                privacy=privacy,
            )
        raise YouTubeUploadError(f"Upload failed: {e}")


def add_to_playlist(youtube, video_id: str, playlist_id: str) -> None:
    """
    Add a video to a YouTube playlist.

    This is a thin wrapper over ``playlistItems().insert``. Errors propagate
    to the caller so the caller can decide whether playlist-add failure
    should fail the broader operation or just be logged. The upload helpers
    in this module wrap calls to this function in try/except and downgrade
    failures to a warning, because a successful upload should never be rolled
    back over a playlist-add error.

    Args:
        youtube: Authenticated YouTube API service.
        video_id: YouTube video ID just uploaded.
        playlist_id: YouTube playlist ID to append to.
    """
    youtube.playlistItems().insert(
        part="snippet",
        body={
            "snippet": {
                "playlistId": playlist_id,
                "resourceId": {"kind": "youtube#video", "videoId": video_id},
            }
        },
    ).execute()
    logger.info(f"Added to playlist: {playlist_id}")


def list_playlists() -> list:
    """
    List user's YouTube playlists.

    Returns:
        List of dictionaries with playlist id and title
    """
    try:
        youtube = authenticate_youtube()
        response = youtube.playlists().list(part="snippet", mine=True, maxResults=50).execute()

        playlists = []
        for item in response.get("items", []):
            playlists.append(
                {"id": item["id"], "title": item["snippet"]["title"]}
            )
        return playlists
    except Exception as e:
        logger.error(f"Failed to list playlists: {e}")
        return []


def create_playlist(title: str, description: str = "", privacy: str = "unlisted") -> Optional[str]:
    """
    Create a new YouTube playlist.

    Args:
        title: Playlist title
        description: Playlist description
        privacy: Privacy setting

    Returns:
        Playlist ID if successful, None otherwise
    """
    try:
        youtube = authenticate_youtube()
        response = youtube.playlists().insert(
            part="snippet,status",
            body={
                "snippet": {"title": title, "description": description},
                "status": {"privacyStatus": privacy},
            },
        ).execute()
        playlist_id = response["id"]
        logger.info(f"Created playlist: {title} (ID: {playlist_id})")
        return playlist_id
    except Exception as e:
        logger.error(f"Failed to create playlist: {e}")
        return None


# Cache for uploaded source video IDs
_uploaded_source_ids_cache: Optional[dict] = None


def _extract_source_video_ids(description: str) -> List[str]:
    """Every source id a description records, in order. A video joined from
    several sources (scripts/render_joined_episodes.py) has one line per source."""
    import re

    pattern = (
        r"Original:\s*https?://(?:(?:www\.)?youtube\.com/watch\?v=|youtu\.be/)"
        r"([a-zA-Z0-9_-]{11})"
    )
    return list(dict.fromkeys(re.findall(pattern, description)))


def _extract_source_video_id(description: str) -> Optional[str]:
    """
    Extract the original source video ID from an uploaded video's description.

    The description footer contains: 📺 Original: https://youtube.com/watch?v={video_id}

    Args:
        description: Video description text

    Returns:
        Original video ID if found, None otherwise
    """
    ids = _extract_source_video_ids(description)
    return ids[0] if ids else None


def get_uploaded_source_ids(force_refresh: bool = False) -> dict:
    """
    Get a mapping of source video IDs to uploaded video info.

    Reads the ``Original:`` lines back out of every upload's description. The title
    is not looked at: uploads carry the source's own title, and a filter on the old
    "[No Background Music]" suffix hid 58 of 81 uploads from this check (2026-12-24).

    Args:
        force_refresh: Force refresh of the cache

    Returns:
        Dict mapping source_video_id -> {"uploaded_id": str, "title": str, "url": str}
    """
    global _uploaded_source_ids_cache

    if _uploaded_source_ids_cache is not None and not force_refresh:
        return _uploaded_source_ids_cache

    if not check_upload_dependencies():
        logger.warning("Upload dependencies not installed, cannot check for duplicates")
        return {}

    try:
        youtube = authenticate_youtube()

        # Get user's channel ID
        channels_response = youtube.channels().list(part="contentDetails", mine=True).execute()

        if not channels_response.get("items"):
            logger.warning("Could not find user's channel")
            return {}

        uploads_playlist_id = channels_response["items"][0]["contentDetails"]["relatedPlaylists"][
            "uploads"
        ]

        # Fetch all uploaded videos
        source_ids = {}
        next_page_token = None

        while True:
            playlist_response = youtube.playlistItems().list(
                part="snippet",
                playlistId=uploads_playlist_id,
                maxResults=50,
                pageToken=next_page_token,
            ).execute()

            for item in playlist_response.get("items", []):
                snippet = item["snippet"]
                title = snippet.get("title", "")
                description = snippet.get("description", "")
                video_id = snippet["resourceId"]["videoId"]

                for source_id in _extract_source_video_ids(description):
                    source_ids[source_id] = {
                        "uploaded_id": video_id,
                        "title": title,
                        "url": f"https://youtube.com/watch?v={video_id}",
                    }

            next_page_token = playlist_response.get("nextPageToken")
            if not next_page_token:
                break

        _uploaded_source_ids_cache = source_ids
        logger.info(f"Found {len(source_ids)} already-processed videos on channel")
        return source_ids

    except Exception as e:
        logger.error(f"Failed to fetch uploaded videos: {e}")
        return {}


def is_video_already_uploaded(source_video_id: str, force_refresh: bool = False) -> Optional[dict]:
    """
    Check if a source video has already been processed and uploaded.

    Args:
        source_video_id: The original YouTube video ID to check
        force_refresh: Force refresh the cache of uploaded videos

    Returns:
        Dict with uploaded video info if already uploaded, None otherwise
        {"uploaded_id": str, "title": str, "url": str}
    """
    uploaded = get_uploaded_source_ids(force_refresh=force_refresh)
    return uploaded.get(source_video_id)


def clear_upload_cache() -> None:
    """Clear the uploaded videos cache, forcing a refresh on next check."""
    global _uploaded_source_ids_cache
    _uploaded_source_ids_cache = None
    logger.debug("Upload cache cleared")
