"""How each quality choice is turned into yt-dlp options.

- No watermark: TikTok offers one copy with its logo burned in (yt-dlp labels it "watermarked").
  Every choice skips it. It is only used if a post has nothing else, which hasn't been seen in practice.
- Plays everywhere: "best" and "720p" pick H.264 or HEVC video with AAC audio in an MP4, which plays in
  Photos, QuickTime, Windows and every browser. YouTube's 1440p/4K copies are VP9/AV1, so "max" exists
  for those, at the cost of some players (older QuickTime/Photos) not opening the file.
- Sizes are compared by the short side, so a 1080x1920 vertical video counts as 1080p. Labels use the usual
  names (a 1920x818 widescreen film is called 1080p).
"""

from __future__ import annotations

QUALITIES = ("best", "max", "720p", "audio")
DEFAULT_QUALITY = "best"

NO_WATERMARK = "[format_note!*=?watermark]"
PLAYS_EVERYWHERE = "[vcodec~='^(avc|h264|hev|hvc|h265)']"
AAC = "[acodec~='^(mp4a|aac)']"


def _compatible_video() -> str:
    v = PLAYS_EVERYWHERE + NO_WATERMARK
    return "/".join(
        [
            f"bv*{v}+ba{AAC}",  # separate video and audio streams (YouTube, Instagram)
            f"bv*{v}+ba",
            f"b{v}",  # one file with both (TikTok, X)
            f"bv*{NO_WATERMARK}+ba/b{NO_WATERMARK}",  # nothing compatible: best clean copy
            "bv*+ba/b",
        ]
    )


def options_for(quality: str) -> dict:
    """yt-dlp options for a quality choice. Unknown choices raise ValueError."""
    if quality == "best":
        return {"format": _compatible_video(), "format_sort": ["res", "fps", "tbr"], "merge_output_format": "mp4"}
    if quality == "720p":
        return {"format": _compatible_video(), "format_sort": ["res:720", "fps", "tbr"], "merge_output_format": "mp4"}
    if quality == "max":
        return {
            "format": f"bv*{NO_WATERMARK}+ba{AAC}/bv*{NO_WATERMARK}+ba/b{NO_WATERMARK}/bv*+ba/b",
            "format_sort": ["res", "fps", "tbr"],
            "merge_output_format": "mp4",
        }
    if quality == "audio":
        return {
            "format": f"ba{AAC}/ba/b{NO_WATERMARK}/b",
            # Keeps AAC as it is; anything else is converted to AAC. The result is always .m4a.
            "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "m4a"}],
        }
    raise ValueError(f"Unknown quality {quality!r}. Choose one of: {', '.join(QUALITIES)}.")


STANDARD_SIZES = (144, 240, 360, 480, 540, 720, 1080, 1440, 2160, 4320)


def size_label(width: int | None, height: int | None) -> int:
    """The usual name for a picture size: 1920x1080 and 1080x1920 are both 1080p, and so is a widescreen
    film at 1920x818 (it's named after its width, as if it were 16:9)."""
    sides = [x for x in (width, height) if x]
    short, long = min(sides), max(sides)
    p = max(short, long * 9 / 16) if len(sides) == 2 else short
    return max((s for s in STANDARD_SIZES if s <= p * 1.05), default=short)


def describe(chosen: dict) -> str:
    """A short label for what a choice resolved to, like '1080p', '2160p · 60fps' or 'Audio (M4A)'."""
    width, height = chosen.get("width"), chosen.get("height")
    if not height and not width:
        if chosen.get("vcodec") in (None, "none") and chosen.get("acodec") not in (None, "none"):
            return "Audio (M4A)"
        return "Original"
    label = size_label(width, height)
    fps = chosen.get("fps")
    return f"{label}p · {round(fps)}fps" if fps and fps > 31 else f"{label}p"
