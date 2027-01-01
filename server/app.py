"""Video Saver server: paste a link from a social site, get the video in the best quality, without a watermark.

Run it on your Mac with ./start.sh (see README.md). It serves:
  - a web page at /           paste a link, preview it, download it (works on your phone over Wi-Fi)
  - a small JSON API at /api  used by the page and by the optional iPhone app (docs/API.md)

Every API call needs the API key from server/.env, so other devices on your network can't use it.
"""

from __future__ import annotations

import atexit
import copy
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import imageio_ffmpeg
import yt_dlp
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import formats
import sites

VERSION = "2.3.0"
HERE = Path(__file__).resolve().parent
ENV_FILE = HERE / ".env"
STATIC = HERE / "static"

MAX_MB = int(os.environ.get("VIDEO_SAVER_MAX_MB", "2048"))  # refuse any single file over this size
JOB_TTL_SECONDS = 30 * 60  # finished downloads are kept this long, then deleted
MAX_PARALLEL = 2  # downloads at the same time; more wait their turn
MAX_WAITING = 10  # downloads waiting their turn; more are refused until some finish
MAX_FAILED_KEYS = 10  # wrong keys from one address before it's locked out...
LOCKOUT_SECONDS = 15 * 60  # ...for this long


# ---------- settings ----------

def load_api_key() -> str:
    """VIDEO_SAVER_KEY from the environment or server/.env, created on first run."""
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

# Optional: a cookies.txt exported from YOUR OWN browser session, for when a site (usually Instagram)
# asks for a login even on public posts. Leave unset otherwise. Never share that file.
COOKIES_FILE = os.environ.get("VIDEO_SAVER_COOKIES")


def ydl_options(quality: str = formats.DEFAULT_QUALITY, **extra) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
        "max_filesize": MAX_MB * 1024 * 1024,
        "socket_timeout": 20,
        "retries": 3,
        # Only site-specific extractors: never the "generic" one that would fetch any page.
        "allowed_extractors": ["default", "-generic"],
        # YouTube works best with a JavaScript runtime; whichever of these is installed is used.
        "js_runtimes": {"deno": {}, "node": {}},
        **formats.options_for(quality),
    }
    if COOKIES_FILE:
        opts["cookiefile"] = COOKIES_FILE
    opts.update(extra)
    return opts


# ---------- helpers ----------

def friendly_error(err: Exception) -> str:
    msg = re.sub(r"\x1b\[[0-9;]*m", "", str(err))  # strip terminal colors
    low = msg.lower()
    if "ip address is blocked" in low:
        # yt-dlp's wording for TikTok's status 10204, which TikTok's own page calls "status_deleted": the post
        # was deleted, or TikTok shows it in its app but not on its website (common for licensed sports clips).
        return (
            "TikTok says this post isn't available on its website. "
            "It may have been deleted, or TikTok only shows it in its app, so it can't be saved."
        )
    if "not available in your country" in low or "geo" in low:
        return "That video isn't available in your country."
    if "403" in low or "forbidden" in low:
        return "The site refused the download. Try again in a minute; if it keeps happening, update: ./start.sh --update"
    if "private" in low:
        return "That video is private. Only public videos can be saved."
    if "login" in low or "cookies" in low or "rate-limit" in low or "sign in" in low:
        return (
            "The site wants a login for that video. It may be private, or the site is limiting requests. "
            "Try again in a few minutes."
        )
    if "no video" in low or "unsupported url" in low or "unable to extract" in low or "no suitable" in low:
        return "Couldn't find a video at that link. Check that the post has a video."
    if "larger than" in low or "max_filesize" in low or "file is larger" in low:
        return f"That video is too large (over {MAX_MB} MB)."
    if "timed out" in low or "connection" in low or "network" in low:
        return "Couldn't reach the site. Check the Mac's internet connection and try again."
    return "Couldn't get that video. The link may be wrong, or the site changed something (try updating: ./start.sh --update)."


def safe_filename(title: str, ext: str = "mp4") -> str:
    name = re.sub(r"[^\w\- ]+", "", title or "video", flags=re.UNICODE)
    name = re.sub(r"\s+", " ", name).strip()[:80] or "video"
    return f"{name}.{ext}"


def first_entry(data: dict) -> dict:
    """A post with several videos (a carousel) comes back as a playlist: use its first video."""
    if data.get("_type") in ("playlist", "multi_video") and data.get("entries"):
        return next((e for e in data["entries"] if e), data)
    return data


def last_thumbnail(data: dict) -> str | None:
    """The last (usually largest) thumbnail with an address, for sites that don't name a main one."""
    return next((t.get("url") for t in reversed(data.get("thumbnails") or []) if t.get("url")), None)


def check_url(url: str) -> tuple[str, str]:
    url = (url or "").strip()
    if not sites.site_for(url):
        raise HTTPException(status_code=400, detail="That link isn't from a supported site. See the list under the box.")
    url = sites.expand_short_link(url)
    return url, sites.site_for(url) or ""


def check_quality(quality: str | None) -> str:
    quality = quality or formats.DEFAULT_QUALITY
    if quality not in formats.QUALITIES:
        raise HTTPException(status_code=400, detail=f"Quality must be one of: {', '.join(formats.QUALITIES)}.")
    return quality


def look_up(url: str, ydl: yt_dlp.YoutubeDL | None = None) -> dict:
    """Read a post without downloading it. Raises HTTPException with a friendly message.

    Pass the YoutubeDL that will download it: some sites (TikTok) only allow the download from the
    session that read the post, because reading it sets cookies the video address needs.
    """
    own = ydl is None
    ydl = ydl or yt_dlp.YoutubeDL(ydl_options(skip_download=True))
    try:
        raw = first_entry(ydl.extract_info(url, download=False, process=False))
        if raw.get("_type") in ("url", "url_transparent"):  # a carousel entry that still needs reading
            raw = ydl.extract_info(raw["url"], download=False, process=False)
    except Exception as err:  # yt-dlp raises many error types
        raise HTTPException(status_code=422, detail=friendly_error(err)) from err
    finally:
        if own:
            ydl.close()
    if raw.get("is_live") or raw.get("live_status") in ("is_live", "is_upcoming"):
        raise HTTPException(status_code=422, detail="Live streams can't be saved. Try again after the stream ends.")
    return raw


def resolve(raw: dict, quality: str) -> dict | None:
    """What a quality choice would download for this post, or None if nothing fits."""
    try:
        with yt_dlp.YoutubeDL(ydl_options(quality, skip_download=True)) as ydl:
            return ydl.process_ie_result(copy.deepcopy(raw), download=False)
    except Exception:
        return None


# ---------- download jobs ----------

@dataclass
class Job:
    id: str
    url: str
    site: str
    quality: str
    title: str = ""
    status: str = "queued"  # queued -> downloading -> finishing -> done | error
    progress: float = 0.0  # 0..1
    speed: float | None = None  # bytes per second
    eta: int | None = None  # seconds
    error: str = ""
    filename: str = ""
    path: Path | None = None
    size: int | None = None
    workdir: Path = field(default_factory=lambda: Path(tempfile.mkdtemp(prefix="video-saver-")))
    created: float = field(default_factory=time.time)
    parts: dict = field(default_factory=dict)  # file -> fraction downloaded (video and audio come separately)
    expected_parts: int = 1

    def public(self) -> dict:
        return {
            "id": self.id,
            "site": self.site,
            "quality": self.quality,
            "title": self.title,
            "status": self.status,
            "progress": round(self.progress, 3),
            "speed": self.speed,
            "eta": self.eta,
            "error": self.error,
            "filename": self.filename,
            "size": self.size,
            "file": f"/api/jobs/{self.id}/file" if self.status == "done" else None,
        }


JOBS: dict[str, Job] = {}
JOBS_LOCK = threading.Lock()
POOL = ThreadPoolExecutor(max_workers=MAX_PARALLEL, thread_name_prefix="download")


def purge_old_jobs(now: float | None = None) -> None:
    now = now or time.time()
    with JOBS_LOCK:
        old = [j for j in JOBS.values() if now - j.created > JOB_TTL_SECONDS and j.status in ("done", "error")]
        for job in old:
            del JOBS[job.id]
    for job in old:
        shutil.rmtree(job.workdir, ignore_errors=True)


def _cleanup_forever() -> None:
    while True:
        time.sleep(60)
        purge_old_jobs()


def _cleanup_on_exit() -> None:
    with JOBS_LOCK:
        jobs = list(JOBS.values())
    for job in jobs:
        shutil.rmtree(job.workdir, ignore_errors=True)


threading.Thread(target=_cleanup_forever, name="cleanup", daemon=True).start()
atexit.register(_cleanup_on_exit)


def run_job(job: Job) -> None:
    def on_progress(d: dict) -> None:
        name = d.get("filename") or d.get("tmpfilename") or "file"
        if d["status"] == "downloading":
            job.status = "downloading"
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            if total:
                job.parts[name] = min((d.get("downloaded_bytes") or 0) / total, 1.0)
            job.speed, job.eta = d.get("speed"), d.get("eta")
        elif d["status"] == "finished":
            job.parts[name] = 1.0
        job.progress = min(sum(job.parts.values()) / max(job.expected_parts, len(job.parts)), 1.0)

    def on_postprocess(d: dict) -> None:
        job.status = "finishing"

    try:
        # Sites (mostly YouTube) sometimes refuse a download with "403 Forbidden"; a fresh session usually works.
        for attempt in (1, 2):
            job.parts.clear()
            opts = ydl_options(
                job.quality,
                outtmpl=str(job.workdir / "%(id)s.%(ext)s"),
                progress_hooks=[on_progress],
                postprocessor_hooks=[on_postprocess],
            )
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    raw = look_up(job.url, ydl)
                    job.title = raw.get("title") or raw.get("description") or job.title
                    chosen = resolve(raw, job.quality)
                    job.expected_parts = len((chosen or {}).get("requested_formats") or [None])
                    data = first_entry(ydl.process_ie_result(raw, download=True))
                break
            except Exception as err:
                refused = "403" in str(err) or "forbidden" in str(err).lower()
                if attempt == 2 or not refused:
                    raise
                for leftover in job.workdir.iterdir():
                    leftover.unlink(missing_ok=True)
        files = [p for p in job.workdir.iterdir() if p.is_file() and p.suffix in (".mp4", ".m4a", ".mov", ".webm", ".mkv")]
        if not files:
            raise RuntimeError("no video file")
        path = max(files, key=lambda p: p.stat().st_size)
        job.path, job.size = path, path.stat().st_size
        job.filename = safe_filename(data.get("title") or job.title or data.get("id") or "video", path.suffix.lstrip("."))
        job.progress, job.status = 1.0, "done"
    except HTTPException as err:
        job.status, job.error = "error", str(err.detail)
    except Exception as err:
        no_file = str(err) == "no video file"
        job.status, job.error = "error", "The site didn't return a video file." if no_file else friendly_error(err)


# ---------- API ----------

app = FastAPI(title="Video Saver", version=VERSION, docs_url=None, redoc_url=None)


FAILED_KEYS: dict[str, list[float]] = {}  # address -> times of recent wrong keys
FAILED_LOCK = threading.Lock()


def client_address(request: Request) -> str:
    """Who is asking. Through Tailscale Funnel every request comes from this Mac, with the real address in
    X-Forwarded-For, so that header is trusted only from this Mac itself."""
    peer = request.client.host if request.client else ""
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return forwarded if forwarded and peer in ("127.0.0.1", "::1") else peer


def require_key(request: Request, x_api_key: str = Header(default="")) -> None:
    who, now = client_address(request), time.time()
    with FAILED_LOCK:
        recent = [t for t in FAILED_KEYS.get(who, []) if now - t < LOCKOUT_SECONDS]
        FAILED_KEYS[who] = recent
        if len(recent) >= MAX_FAILED_KEYS:
            raise HTTPException(status_code=429, detail="Too many wrong keys. Try again in 15 minutes.")
        if not secrets.compare_digest(x_api_key.encode(), API_KEY.encode()):
            recent.append(now)
            raise HTTPException(status_code=401, detail="Wrong or missing API key.")
        FAILED_KEYS.pop(who, None)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    return response


class LinkIn(BaseModel):
    url: str
    quality: str | None = None


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "version": VERSION, "sites": [s.name for s in sites.SITES], "qualities": list(formats.QUALITIES)}


@app.post("/api/info", dependencies=[Depends(require_key)])
def info(body: LinkIn) -> dict:
    """Preview a post: title, thumbnail, and what each quality choice would give."""
    url, site = check_url(body.url)
    raw = look_up(url)
    options = {}
    for quality in formats.QUALITIES:
        chosen = resolve(raw, quality)
        if chosen:
            options[quality] = formats.describe(chosen)
    if not options:
        raise HTTPException(status_code=422, detail="Couldn't find a video at that link. Check that the post has a video.")
    return {
        "site": site,
        "title": raw.get("title") or raw.get("description") or "Video",
        "uploader": raw.get("uploader") or raw.get("channel") or raw.get("creator") or "",
        "duration": raw.get("duration"),
        "thumbnail": raw.get("thumbnail") or last_thumbnail(raw),
        "url": raw.get("webpage_url") or url,
        "qualities": options,
    }


@app.post("/api/jobs", dependencies=[Depends(require_key)], status_code=202)
def start_job(body: LinkIn) -> dict:
    """Start downloading in the background. Poll GET /api/jobs/{id} for progress."""
    purge_old_jobs()
    url, site = check_url(body.url)
    with JOBS_LOCK:
        waiting = sum(1 for j in JOBS.values() if j.status in ("queued", "downloading", "finishing"))
    if waiting >= MAX_PARALLEL + MAX_WAITING:
        raise HTTPException(status_code=429, detail="Too many downloads at once. Try again when some have finished.")
    job = Job(id=secrets.token_urlsafe(16), url=url, site=site, quality=check_quality(body.quality))
    with JOBS_LOCK:
        JOBS[job.id] = job
    POOL.submit(run_job, job)
    return job.public()


def get_job(job_id: str) -> Job:
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="That download has expired. Start it again.")
    return job


@app.get("/api/jobs/{job_id}", dependencies=[Depends(require_key)])
def job_status(job_id: str) -> dict:
    return get_job(job_id).public()


@app.get("/api/jobs/{job_id}/file")
def job_file(job_id: str) -> FileResponse:
    """The finished file. No key needed: the job id is a long random secret, so the browser can open it
    as a normal download (which also works in Safari on iPhone)."""
    job = get_job(job_id)
    if job.status != "done" or not job.path or not job.path.exists():
        raise HTTPException(status_code=409, detail="That download isn't ready yet.")
    media_type = "audio/mp4" if job.path.suffix == ".m4a" else "video/mp4"
    return FileResponse(job.path, media_type=media_type, filename=job.filename)


@app.post("/api/download", dependencies=[Depends(require_key)])
def download(body: LinkIn, cleanup: BackgroundTasks) -> FileResponse:
    """Download and return the file in one request (used by the iPhone app)."""
    url, site = check_url(body.url)
    job = Job(id=secrets.token_urlsafe(16), url=url, site=site, quality=check_quality(body.quality))
    cleanup.add_task(shutil.rmtree, job.workdir, ignore_errors=True)
    run_job(job)
    if job.status != "done" or not job.path:
        raise HTTPException(status_code=422, detail=job.error or "Couldn't get that video.")
    media_type = "audio/mp4" if job.path.suffix == ".m4a" else "video/mp4"
    return FileResponse(job.path, media_type=media_type, filename=job.filename)


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")


# ---------- start ----------

def lan_address() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))  # no packets are sent; this just picks the Wi-Fi address
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


TAILSCALE = ("tailscale", "/Applications/Tailscale.app/Contents/MacOS/Tailscale")


def public_address() -> str | None:
    """The https:// address Tailscale Funnel gives this Mac, if Funnel is on (docs/GO-LIVE.md)."""
    if os.environ.get("VIDEO_SAVER_PUBLIC_URL"):
        return os.environ["VIDEO_SAVER_PUBLIC_URL"].rstrip("/")
    for binary in TAILSCALE:
        try:
            result = subprocess.run([binary, "funnel", "status", "--json"], capture_output=True, text=True, timeout=5)
            status = json.loads(result.stdout or "{}")
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
        for host_port, funnel_on in (status.get("AllowFunnel") or {}).items():
            if funnel_on:
                host, _, port = host_port.rpartition(":")
                return f"https://{host}" + ("" if port == "443" else f":{port}")
    return None


def print_banner(port: int) -> str:
    local = f"http://localhost:{port}/#key={API_KEY}"
    phone = f"http://{lan_address()}:{port}/#key={API_KEY}"
    public = public_address()
    anywhere = f"{public}/#key={API_KEY}" if public else None
    print("\n  Video Saver is running.\n")
    print(f"  On this Mac:            {local}")
    print(f"  On your phone (Wi-Fi):  {phone}")
    if anywhere:
        print(f"  From anywhere:          {anywhere}")
    try:
        import qrcode

        qr = qrcode.QRCode(border=1)
        qr.add_data(anywhere or phone)
        print(f"\n  Or scan this with your phone's camera ({'works anywhere' if anywhere else 'same Wi-Fi'}):\n")
        qr.print_ascii(invert=True)
    except ImportError:
        pass
    print("\n  Keep this running while you use it. Press Ctrl+C to stop.\n")
    return local


if __name__ == "__main__":
    import webbrowser

    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    local_url = print_banner(port)
    if not os.environ.get("VIDEO_SAVER_NO_BROWSER"):
        threading.Timer(1.5, webbrowser.open, [local_url]).start()
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")
