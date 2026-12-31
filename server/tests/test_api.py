import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app as server

client = TestClient(server.app)
KEY = {"X-API-Key": "test-key"}
TIKTOK = "https://www.tiktok.com/@a/video/1"

FORMATS = [
    {"format_id": "download", "ext": "mp4", "vcodec": "h264", "acodec": "aac", "format_note": "watermarked", "width": 576, "height": 1024, "url": "https://x/1"},
    {"format_id": "hd", "ext": "mp4", "vcodec": "h265", "acodec": "aac", "width": 1080, "height": 1920, "url": "https://x/2"},
]


class FakeYDL:
    """Stands in for yt_dlp.YoutubeDL: same calls, no network."""

    refused_once = False

    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def close(self):
        pass

    def extract_info(self, url, download=False, process=True):
        if "broken" in url:
            raise Exception("ERROR: [TikTok] 1: Requested content is not available, rate-limit reached or login required")
        if "gone" in url:
            raise Exception("ERROR: [TikTok] 7725272988681030925: Your IP address is blocked from accessing this post")
        if "private" in url:
            raise Exception("ERROR: [Instagram] 1: This video is private")
        info = {"id": "123", "title": "My: clip/1 🎬", "uploader": "someone", "duration": 12, "thumbnail": "https://x/t.jpg",
                "webpage_url": url, "formats": [dict(f) for f in FORMATS]}
        if "live" in url:
            info["is_live"] = True
        info["_read_by"] = self
        return info

    def process_ie_result(self, info, download=False):
        if download:
            assert info.get("_read_by") is self, "must download with the session that read the post"
            if "flaky" in info["webpage_url"] and not FakeYDL.refused_once:
                FakeYDL.refused_once = True
                raise Exception("ERROR: unable to download video data: HTTP Error 403: Forbidden")
        quality = next(q for q in server.formats.QUALITIES if server.formats.options_for(q)["format"] == self.opts["format"])
        chosen = {**info, "width": 1080, "height": 1920} if quality != "audio" else {**info, "vcodec": "none", "acodec": "aac"}
        if download:
            for hook in self.opts.get("progress_hooks", []):
                hook({"status": "downloading", "filename": "a", "downloaded_bytes": 50, "total_bytes": 100, "speed": 1000, "eta": 1})
                hook({"status": "finished", "filename": "a", "total_bytes": 100})
            ext = "m4a" if quality == "audio" else "mp4"
            out = Path(self.opts["outtmpl"].replace("%(id)s", "123").replace("%(ext)s", ext))
            out.write_bytes(b"\x00\x00\x00\x18ftypmp42fake")
        return chosen


@pytest.fixture(autouse=True)
def fresh_lockouts():
    server.FAILED_KEYS.clear()
    yield
    server.FAILED_KEYS.clear()


@pytest.fixture(autouse=True)
def fake_ydl(monkeypatch):
    monkeypatch.setattr(server.yt_dlp, "YoutubeDL", FakeYDL)
    monkeypatch.setattr(server.sites, "expand_short_link", lambda url: url)


def wait_for(job_id):
    for _ in range(100):
        job = client.get(f"/api/jobs/{job_id}", headers=KEY).json()
        if job["status"] in ("done", "error"):
            return job
        time.sleep(0.02)
    raise AssertionError("job never finished")


def test_page_and_health_need_no_key():
    assert "Video Saver" in client.get("/").text
    health = client.get("/api/health").json()
    assert health["ok"] is True and "TikTok" in health["sites"] and health["qualities"] == ["best", "max", "720p", "audio"]


@pytest.mark.parametrize("method,path", [("post", "/api/info"), ("post", "/api/jobs"), ("get", "/api/jobs/x"), ("post", "/api/download")])
def test_key_required(method, path):
    kwargs = {"json": {"url": TIKTOK}} if method == "post" else {}
    assert getattr(client, method)(path, **kwargs).status_code == 401
    assert getattr(client, method)(path, headers={"X-API-Key": "wrong"}, **kwargs).status_code == 401


def test_unsupported_site_and_quality_rejected():
    assert client.post("/api/info", json={"url": "https://example.com/v.mp4"}, headers=KEY).status_code == 400
    assert client.post("/api/jobs", json={"url": TIKTOK, "quality": "8k"}, headers=KEY).status_code == 400


def test_info_lists_quality_choices():
    r = client.post("/api/info", json={"url": TIKTOK}, headers=KEY)
    assert r.status_code == 200
    body = r.json()
    assert body["site"] == "TikTok" and body["title"] == "My: clip/1 🎬" and body["duration"] == 12
    assert body["qualities"] == {"best": "1080p", "max": "1080p", "720p": "1080p", "audio": "Audio (M4A)"}


def test_friendly_errors():
    r = client.post("/api/info", json={"url": "https://www.tiktok.com/@a/video/broken"}, headers=KEY)
    assert r.status_code == 422 and "login" in r.json()["detail"]
    r = client.post("/api/info", json={"url": "https://www.instagram.com/reel/private/"}, headers=KEY)
    assert r.status_code == 422 and "private" in r.json()["detail"]
    r = client.post("/api/info", json={"url": "https://www.tiktok.com/@a/video/gone"}, headers=KEY)
    assert r.status_code == 422 and "isn't available on its website" in r.json()["detail"]
    r = client.post("/api/info", json={"url": "https://www.youtube.com/watch?v=live"}, headers=KEY)
    assert r.status_code == 422 and "Live streams" in r.json()["detail"]


def test_job_downloads_in_the_background_with_progress():
    started = client.post("/api/jobs", json={"url": TIKTOK}, headers=KEY)
    assert started.status_code == 202
    job = wait_for(started.json()["id"])
    assert job["status"] == "done" and job["progress"] == 1.0 and job["quality"] == "best"
    assert job["filename"] == "My clip1.mp4"  # made safe for every system
    file = client.get(job["file"])  # no key needed: the id is the secret
    assert file.status_code == 200 and file.headers["content-type"] == "video/mp4"
    assert file.content.startswith(b"\x00\x00\x00\x18ftyp")


def test_audio_job_gives_m4a():
    job = wait_for(client.post("/api/jobs", json={"url": TIKTOK, "quality": "audio"}, headers=KEY).json()["id"])
    assert job["filename"].endswith(".m4a")
    assert client.get(job["file"]).headers["content-type"] == "audio/mp4"


def test_a_refused_download_is_retried_once():
    FakeYDL.refused_once = False
    job = wait_for(client.post("/api/jobs", json={"url": "https://www.youtube.com/watch?v=flaky"}, headers=KEY).json()["id"])
    assert FakeYDL.refused_once and job["status"] == "done"


def test_failed_job_reports_why():
    job = wait_for(client.post("/api/jobs", json={"url": "https://www.tiktok.com/@a/video/broken"}, headers=KEY).json()["id"])
    assert job["status"] == "error" and "login" in job["error"] and job["file"] is None


def test_unknown_or_expired_job():
    assert client.get("/api/jobs/nope", headers=KEY).status_code == 404
    assert client.get("/api/jobs/nope/file").status_code == 404


def test_old_jobs_and_their_files_are_deleted():
    job = wait_for(client.post("/api/jobs", json={"url": TIKTOK}, headers=KEY).json()["id"])
    workdir = server.JOBS[job["id"]].workdir
    assert workdir.exists()
    server.purge_old_jobs(now=time.time() + server.JOB_TTL_SECONDS + 1)
    assert job["id"] not in server.JOBS and not workdir.exists()


def test_one_step_download_for_the_iphone_app():
    r = client.post("/api/download", json={"url": TIKTOK}, headers=KEY)
    assert r.status_code == 200 and r.headers["content-type"] == "video/mp4"
    assert "My%20clip1.mp4" in r.headers["content-disposition"]


@pytest.mark.parametrize(
    "title,name",
    [("My: clip/1", "My clip1.mp4"), ("ሰላም ዓለም", "ሰላም ዓለም.mp4"), ("../../etc/passwd", "etcpasswd.mp4"), ("", "video.mp4"), ("a" * 200, "a" * 80 + ".mp4")],
)
def test_safe_filename(title, name):
    assert server.safe_filename(title) == name


def test_wrong_keys_lock_out_that_address_only():
    # The test client's address is 'testclient'.
    for _ in range(server.MAX_FAILED_KEYS):
        assert client.get("/api/jobs/x", headers={"X-API-Key": "guess"}).status_code == 401
    # Locked out now, even with the right key...
    assert client.get("/api/jobs/x", headers=KEY).status_code == 429
    # ...but another address is not.
    server.FAILED_KEYS["203.0.113.9"] = server.FAILED_KEYS.pop("testclient")
    assert client.get("/api/jobs/x", headers=KEY).status_code == 404


def test_forwarded_address_is_only_trusted_from_this_mac():
    class Req:
        def __init__(self, peer, forwarded):
            self.client = type("C", (), {"host": peer})()
            self.headers = {"x-forwarded-for": forwarded}

    assert server.client_address(Req("127.0.0.1", "203.0.113.9, 10.0.0.1")) == "203.0.113.9"
    assert server.client_address(Req("192.168.1.50", "203.0.113.9")) == "192.168.1.50"  # can't fake it from the LAN
    assert server.client_address(Req("127.0.0.1", "")) == "127.0.0.1"


def test_a_right_key_clears_earlier_mistakes():
    for _ in range(server.MAX_FAILED_KEYS - 1):
        client.get("/api/jobs/x", headers={"X-API-Key": "typo"})
    assert client.get("/api/jobs/x", headers=KEY).status_code == 404
    assert client.get("/api/jobs/x", headers={"X-API-Key": "typo"}).status_code == 401  # count started over


def test_too_many_waiting_downloads_are_refused(monkeypatch):
    monkeypatch.setattr(server.POOL, "submit", lambda *a: None)  # nothing finishes
    codes = [client.post("/api/jobs", json={"url": TIKTOK}, headers=KEY).status_code for _ in range(server.MAX_PARALLEL + server.MAX_WAITING + 1)]
    assert codes[:-1] == [202] * (server.MAX_PARALLEL + server.MAX_WAITING) and codes[-1] == 429
    for job_id in [j for j, job in server.JOBS.items() if job.status == "queued"]:
        server.JOBS.pop(job_id)


def test_security_headers():
    r = client.get("/")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "no-referrer"
    assert r.headers["x-frame-options"] == "DENY"


def test_public_address_from_settings(monkeypatch):
    monkeypatch.setenv("VIDEO_SAVER_PUBLIC_URL", "https://video-saver.example.ts.net/")
    assert server.public_address() == "https://video-saver.example.ts.net"
