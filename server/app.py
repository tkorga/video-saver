"""Video Saver server: turns a TikTok or Instagram link into an MP4 the iPhone app can save.

Run it on your Mac (see README.md). The app talks to it over your home Wi-Fi.
Every request needs the API key from server/.env, so other devices on the network can't use it.
"""

from __future__ import annotations

import os
import re
import secrets
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import imageio_ffmpeg
import yt_dlp
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

HERE = Path(__file__).resolve().parent
ENV_FILE = HERE / ".env"

# Sites the server accepts. Add more later; yt-dlp supports hundreds.
ALLOWED_HOSTS = {
    "tiktok.com": "TikTok",
    "instagram.com": "Instagram",
    "instagr.am": "Instagram",
}

MAX_BYTES = 500 * 1024 * 1024  # refuse anything over 500 MB

# Prefer H.264 MP4 (plays and saves everywhere on iOS); fall back to the best MP4, then anything.
FORMAT = (
    "bv*[ext=mp4][vcodec^=avc1]+ba[ext=m4a]/"
    "b[ext=mp4][vcodec^=avc1]/"
    "bv*[ext=mp4]+ba[ext=m4a]/"
    "b[ext=mp4]/bv*+ba/b"
)


# ---------- settings ----------

def load_api_key() -> str:
    """Read VIDEO_SAVER_KEY from the environment or server/.env, creating one on first run."""
    if os.environ.get("VIDEO_SAVER_KEY"):
        return os.environ["VIDEO_SAVER_KEY"]
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            if line.startswith("VIDEO_SAVER_KEY="):
                return line.split("=", 1)[1].strip()
    key = secrets.token_urlsafe(24)
    ENV_FILE.write_text(f"VIDEO_SAVER_KEY={key}\n")
    ENV_FILE.chmod(0o600)
    return key


API_KEY = load_api_key()

# Optional: a cookies.txt exported from YOUR OWN browser session, for when Instagram
# asks for a login even on public reels. Leave unset otherwise.
COOKIES_FILE = os.environ.get("VIDEO_SAVER_COOKIES")


# ---------- helpers ----------

def site_for(url: str) -> str | None:
    """Return the site name if the link is from an allowed site, else None."""
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    host = parsed.hostname.lower()
    for domain, name in ALLOWED_HOSTS.items():
        if host == domain or host.endswith("." + domain):
            return name
    return None


def ydl_options(**extra) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "format": FORMAT,
        "merge_output_format": "mp4",
        "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
        "max_filesize": MAX_BYTES,
        "socket_timeout": 20,
    }
    if COOKIES_FILE:
        opts["cookiefile"] = COOKIES_FILE
    opts.update(extra)
    return opts


def friendly_error(err: Exception) -> str:
    msg = re.sub(r"\x1b\[[0-9;]*m", "", str(err))  # strip terminal colors
    low = msg.lower()
    if "login" in low or "cookies" in low or "rate-limit" in low:
        return "This site wants a login for that video. It may be private, or the site is limiting requests. Try again later."
    if "private" in low:
        return "That video is private."
    if "unsupported url" in low or "unable to extract" in low:
        return "Couldn't find a video at that link. Check that it's a post with a video."
    if "max_filesize" in low or "larger than" in low:
        return "That video is too large (over 500 MB)."
    return "Couldn't get that video. The link may be wrong, or the site changed something."


def safe_filename(title: str, ext: str = "mp4") -> str:
    name = re.sub(r"[^\w\- ]+", "", title or "video").strip()[:60] or "video"
    return f"{name}.{ext}"


# ---------- API ----------

app = FastAPI(title="Video Saver", docs_url=None, redoc_url=None)


def require_key(x_api_key: str = Header(default="")) -> None:
    if not secrets.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="Wrong or missing API key.")


class LinkIn(BaseModel):
    url: str


def checked_url(body: LinkIn) -> tuple[str, str]:
    url = body.url.strip()
    site = site_for(url)
    if not site:
        raise HTTPException(status_code=400, detail="Only TikTok and Instagram links are supported right now.")
    return url, site


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "sites": sorted(set(ALLOWED_HOSTS.values()))}


@app.post("/api/info", dependencies=[Depends(require_key)])
def info(body: LinkIn) -> dict:
    """Look up a video without downloading it (for the preview in the app)."""
    url, site = checked_url(body)
    try:
        with yt_dlp.YoutubeDL(ydl_options(skip_download=True)) as ydl:
            data = ydl.extract_info(url, download=False)
    except Exception as err:  # yt-dlp raises many error types
        raise HTTPException(status_code=422, detail=friendly_error(err)) from err
    if data.get("_type") == "playlist" and data.get("entries"):
        data = next(e for e in data["entries"] if e)  # first video of a carousel
    return {
        "site": site,
        "title": data.get("title") or data.get("description") or "Video",
        "uploader": data.get("uploader") or data.get("channel") or "",
        "duration": data.get("duration"),
        "thumbnail": data.get("thumbnail"),
        "url": data.get("webpage_url") or url,
    }


@app.post("/api/download", dependencies=[Depends(require_key)])
def download(body: LinkIn, cleanup: BackgroundTasks) -> FileResponse:
    """Download the video to a temporary folder and send it back as an MP4."""
    url, _site = checked_url(body)
    workdir = Path(tempfile.mkdtemp(prefix="video-saver-"))
    cleanup.add_task(shutil.rmtree, workdir, ignore_errors=True)
    try:
        with yt_dlp.YoutubeDL(ydl_options(outtmpl=str(workdir / "%(id)s.%(ext)s"))) as ydl:
            data = ydl.extract_info(url, download=True)
    except Exception as err:
        raise HTTPException(status_code=422, detail=friendly_error(err)) from err

    files = sorted(workdir.glob("*.mp4")) or sorted(p for p in workdir.iterdir() if p.is_file())
    if not files:
        raise HTTPException(status_code=422, detail="The site didn't return a video file.")
    if data.get("_type") == "playlist" and data.get("entries"):
        data = next(e for e in data["entries"] if e)
    path = files[0]
    return FileResponse(
        path,
        media_type="video/mp4",
        filename=safe_filename(data.get("title") or data.get("id") or "video", path.suffix.lstrip(".") or "mp4"),
    )


if __name__ == "__main__":
    import socket

    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))  # no packets sent; just picks the Wi-Fi address
            lan_ip = s.getsockname()[0]
    except OSError:
        lan_ip = "127.0.0.1"
    print("\nVideo Saver server")
    print(f"  In the app, set Server to:  http://{lan_ip}:{port}")
    print(f"  and API key to:             {API_KEY}\n")
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
