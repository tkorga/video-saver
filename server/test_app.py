"""Offline tests: no network calls, yt-dlp is replaced with a fake."""

import os

os.environ["VIDEO_SAVER_KEY"] = "test-key"

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app as server  # noqa: E402

client = TestClient(server.app)
KEY = {"X-API-Key": "test-key"}


@pytest.mark.parametrize(
    "url,site",
    [
        ("https://www.tiktok.com/@someone/video/7300000000000000000", "TikTok"),
        ("https://vm.tiktok.com/ZMabc123/", "TikTok"),
        ("https://www.instagram.com/reel/Cabc123/", "Instagram"),
        ("https://instagram.com/p/Cabc123/", "Instagram"),
        ("https://www.youtube.com/watch?v=abc", None),
        ("https://eviltiktok.com/video/1", None),  # look-alike domain
        ("https://tiktok.com.evil.io/x", None),
        ("ftp://www.tiktok.com/x", None),
        ("not a url", None),
    ],
)
def test_site_for(url, site):
    assert server.site_for(url) == site


def test_health_needs_no_key():
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["ok"] is True


def test_key_required():
    r = client.post("/api/info", json={"url": "https://www.tiktok.com/@a/video/1"})
    assert r.status_code == 401
    r = client.post("/api/info", json={"url": "https://www.tiktok.com/@a/video/1"}, headers={"X-API-Key": "wrong"})
    assert r.status_code == 401


def test_unsupported_site_rejected():
    r = client.post("/api/info", json={"url": "https://www.youtube.com/watch?v=abc"}, headers=KEY)
    assert r.status_code == 400


class FakeYDL:
    """Stands in for yt_dlp.YoutubeDL."""

    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url, download):
        if "broken" in url:
            raise Exception("ERROR: [Instagram] abc: Requested content is not available, rate-limit reached or login required")
        if download:
            out = Path(self.opts["outtmpl"].replace("%(id)s", "123").replace("%(ext)s", "mp4"))
            out.write_bytes(b"\x00\x00\x00\x18ftypmp42fake")
        return {"id": "123", "title": "My: clip/1", "uploader": "someone", "duration": 12, "thumbnail": "https://x/t.jpg"}


@pytest.fixture
def fake_ydl(monkeypatch):
    monkeypatch.setattr(server.yt_dlp, "YoutubeDL", FakeYDL)


def test_info(fake_ydl):
    r = client.post("/api/info", json={"url": "https://www.tiktok.com/@a/video/1"}, headers=KEY)
    assert r.status_code == 200
    assert r.json() == {
        "site": "TikTok",
        "title": "My: clip/1",
        "uploader": "someone",
        "duration": 12,
        "thumbnail": "https://x/t.jpg",
        "url": "https://www.tiktok.com/@a/video/1",
    }


def test_download_returns_mp4(fake_ydl):
    r = client.post("/api/download", json={"url": "https://www.instagram.com/reel/abc/"}, headers=KEY)
    assert r.status_code == 200
    assert r.headers["content-type"] == "video/mp4"
    assert "My%20clip1.mp4" in r.headers["content-disposition"]  # 'My: clip/1' made safe
    assert r.content.startswith(b"\x00\x00\x00\x18ftyp")


def test_friendly_error(fake_ydl):
    r = client.post("/api/info", json={"url": "https://www.instagram.com/reel/broken/"}, headers=KEY)
    assert r.status_code == 422
    assert "login" in r.json()["detail"]
