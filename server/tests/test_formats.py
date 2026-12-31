import copy

import pytest
import yt_dlp

import formats

# Format lists shaped like what yt-dlp returned for real posts (Dec 2026).
TIKTOK = [
    {"format_id": "download", "ext": "mp4", "vcodec": "h264", "acodec": "aac", "format_note": "watermarked", "preference": -2, "width": 576, "height": 1024, "url": "https://x/1"},
    {"format_id": "h264_540p", "ext": "mp4", "vcodec": "h264", "acodec": "aac", "width": 576, "height": 1024, "preference": -1, "url": "https://x/2"},
    {"format_id": "bytevc1_720p", "ext": "mp4", "vcodec": "h265", "acodec": "aac", "width": 720, "height": 1280, "preference": -1, "url": "https://x/3"},
    {"format_id": "bytevc1_1080p", "ext": "mp4", "vcodec": "h265", "acodec": "aac", "width": 1080, "height": 1920, "preference": -1, "url": "https://x/4"},
    {"format_id": "audio", "ext": "m4a", "vcodec": "none", "acodec": "aac", "url": "https://x/5"},
]
YOUTUBE = [
    {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "abr": 129, "url": "https://y/140"},
    {"format_id": "251", "ext": "webm", "vcodec": "none", "acodec": "opus", "abr": 140, "url": "https://y/251"},
    {"format_id": "298", "ext": "mp4", "vcodec": "avc1.4D4020", "acodec": "none", "width": 1280, "height": 720, "fps": 60, "url": "https://y/298"},
    {"format_id": "299", "ext": "mp4", "vcodec": "avc1.64002A", "acodec": "none", "width": 1920, "height": 1080, "fps": 60, "url": "https://y/299"},
    {"format_id": "303", "ext": "webm", "vcodec": "vp9", "acodec": "none", "width": 1920, "height": 1080, "fps": 60, "url": "https://y/303"},
    {"format_id": "315", "ext": "webm", "vcodec": "vp9", "acodec": "none", "width": 3840, "height": 2160, "fps": 60, "url": "https://y/315"},
    {"format_id": "401", "ext": "mp4", "vcodec": "av01.0.13M.08", "acodec": "none", "width": 3840, "height": 2160, "fps": 60, "url": "https://y/401"},
]


def pick(fmts, quality):
    info = {"id": "1", "title": "t", "extractor": "test", "extractor_key": "Test", "webpage_url": "https://example.com/1", "formats": copy.deepcopy(fmts)}
    opts = {"quiet": True, "skip_download": True, **formats.options_for(quality)}
    with yt_dlp.YoutubeDL(opts) as ydl:
        result = ydl.process_ie_result(info, download=False)
    return result, [f["format_id"] for f in result.get("requested_formats") or [result]]


def test_tiktok_never_picks_the_watermarked_copy():
    for quality in ("best", "max", "720p"):
        _, ids = pick(TIKTOK, quality)
        assert "download" not in ids


def test_tiktok_best_is_full_1080p():
    result, ids = pick(TIKTOK, "best")
    assert ids == ["bytevc1_1080p"]
    assert formats.describe(result) == "1080p"  # vertical 1080x1920 counts as 1080p


def test_tiktok_720p():
    assert pick(TIKTOK, "720p")[1] == ["bytevc1_720p"]


def test_youtube_best_is_1080p_h264_with_aac():
    result, ids = pick(YOUTUBE, "best")
    assert ids == ["299", "140"]
    assert formats.describe(result) == "1080p · 60fps"


def test_youtube_max_is_4k():
    result, ids = pick(YOUTUBE, "max")
    assert ids[0] in ("315", "401") and ids[1] == "140"
    assert formats.describe(result).startswith("2160p")


def test_youtube_720p_and_audio():
    assert pick(YOUTUBE, "720p")[1] == ["298", "140"]
    result, ids = pick(YOUTUBE, "audio")
    assert ids == ["140"]
    assert formats.describe(result) == "Audio (M4A)"


def test_watermarked_copy_is_a_last_resort_only():
    """If a post had nothing but the watermarked copy, it's still better than nothing."""
    assert pick(TIKTOK[:1], "best")[1] == ["download"]


@pytest.mark.parametrize(
    "width,height,label",
    [(1920, 1080, 1080), (1080, 1920, 1080), (1920, 818, 1080), (2048, 872, 1080), (1280, 546, 720), (3840, 2160, 2160),
     (4096, 1716, 2160), (320, 240, 240), (576, 1024, 540), (720, 1280, 720), (None, 360, 360)],
)
def test_size_labels_use_the_usual_names(width, height, label):
    assert formats.size_label(width, height) == label


def test_unknown_quality():
    with pytest.raises(ValueError):
        formats.options_for("8k")
