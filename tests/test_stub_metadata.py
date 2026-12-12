"""The 2026-12-12 incident: a Niloya upload went out titled ``full_nSJck54it8w``
with "From: Unknown", because the metadata lookup failed (the owner blocks
embedded playback, and the lookup only asked embedded clients) and
``download_video_with_metadata`` quietly fell back to the file name."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from yt_audio_filter.exceptions import YouTubeDownloadError
from yt_audio_filter.uploader import YouTubeUploadError
from yt_audio_filter.uploader import is_stub_metadata, upload_to_youtube
from yt_audio_filter.youtube import VideoMetadata


def _meta(title, channel, path="cache/full_nSJck54it8w.mp4"):
    return VideoMetadata(video_id="nSJck54it8w", title=title, description="", channel=channel, tags=[],
                         duration=0, view_count=0, file_path=Path(path))


def test_the_filename_stand_in_is_recognised_as_a_stub():
    assert is_stub_metadata(_meta("full_nSJck54it8w", "Unknown"))
    assert not is_stub_metadata(_meta("Niloya - 40. - 52. Bölümler", "Niloya"))
    assert not is_stub_metadata(_meta("full_nSJck54it8w", "Niloya"))     # a real channel: a real lookup


def test_an_upload_with_stub_metadata_is_refused_before_anything_is_sent(tmp_path):
    video = tmp_path / "full_nSJck54it8w_cut.mp4"
    video.write_bytes(b"x")
    with patch("yt_audio_filter.uploader.authenticate_youtube") as auth:
        with pytest.raises(YouTubeUploadError, match="metadata could not be fetched"):
            upload_to_youtube(video, _meta("full_nSJck54it8w", "Unknown"), privacy="public")
    auth.assert_not_called()


def test_metadata_tries_the_default_clients_before_the_pinned_embedded_ones():
    from yt_audio_filter import yt_metadata

    assert yt_metadata.METADATA_CLIENT_ATTEMPTS[0] is None
    seen = []

    class FakeYDL:
        def __init__(self, opts):
            self.clients = opts["extractor_args"].get("youtube", {}).get("player_client")

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_info(self, url, download=False):
            seen.append(self.clients)
            if self.clients is None:
                raise Exception("transient")              # the default clients fail once ...
            return {"id": "nSJck54it8w", "title": "Niloya - 40. - 52. Bölümler", "channel": "Niloya"}

    fake = MagicMock(YoutubeDL=FakeYDL)
    with patch.dict("sys.modules", {"yt_dlp": fake}), patch.object(yt_metadata, "ensure_ytdlp_available"):
        meta = yt_metadata.fetch_yt_metadata("https://www.youtube.com/watch?v=nSJck54it8w")
    assert seen[0] is None and seen[1]                     # ... and the pinned cascade is tried next
    assert meta.title == "Niloya - 40. - 52. Bölümler" and meta.channel == "Niloya"


def test_metadata_failing_on_every_client_raises():
    from yt_audio_filter import yt_metadata

    class FailingYDL:
        def __init__(self, opts):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_info(self, url, download=False):
            raise Exception("blocked it from display on this website")

    with patch.dict("sys.modules", {"yt_dlp": MagicMock(YoutubeDL=FailingYDL)}), \
            patch.object(yt_metadata, "ensure_ytdlp_available"):
        with pytest.raises(YouTubeDownloadError, match="blocked it from display"):
            yt_metadata.fetch_yt_metadata("https://www.youtube.com/watch?v=nSJck54it8w")
