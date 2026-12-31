import pytest
from yt_dlp.extractor import gen_extractor_classes

import sites

EXTRACTORS = [c for c in gen_extractor_classes() if c.IE_NAME != "generic"]


@pytest.mark.parametrize(
    "url,site",
    [
        ("https://www.tiktok.com/@someone/video/7300000000000000000", "TikTok"),
        ("https://vm.tiktok.com/ZMabc123/", "TikTok"),
        ("https://www.instagram.com/reel/Cabc123/", "Instagram"),
        ("https://youtu.be/dQw4w9WgXcQ", "YouTube"),
        ("https://m.youtube.com/shorts/abcdefghijk", "YouTube"),
        ("https://twitter.com/a/status/1", "X (Twitter)"),
        ("https://x.com/a/status/1", "X (Twitter)"),
        ("https://fb.watch/abc/", "Facebook"),
        ("https://v.redd.it/abc123", "Reddit"),
        ("https://pin.it/abc", "Pinterest"),
        ("HTTPS://WWW.TIKTOK.COM/@a/video/1", "TikTok"),  # any case
        ("  https://www.tiktok.com/@a/video/1  ", "TikTok"),  # pasted with spaces
        ("https://eviltiktok.com/video/1", None),  # look-alike domain
        ("https://tiktok.com.evil.io/x", None),
        ("https://www.threads.net/@a/post/1", None),  # yt-dlp can't read Threads
        ("ftp://www.tiktok.com/x", None),
        ("javascript:alert(1)", None),
        ("http://192.168.1.1/admin", None),
        ("not a url", None),
        ("", None),
    ],
)
def test_site_for(url, site):
    assert sites.site_for(url) == site


@pytest.mark.parametrize("site", sites.SITES, ids=lambda s: s.name)
def test_every_site_has_its_own_extractor(site):
    """Each supported site's example link is handled by a dedicated yt-dlp extractor, not the generic one."""
    assert sites.site_for(site.example) == site.name
    assert any(c.suitable(site.example) for c in EXTRACTORS), f"yt-dlp has no extractor for {site.example}"


def test_short_links_are_followed_on_supported_sites_only():
    hops = {"https://pin.it/abc": "https://www.pinterest.com/pin/123/"}
    assert sites.expand_short_link("https://pin.it/abc", hops.get) == "https://www.pinterest.com/pin/123/"
    # A redirect that leaves the list is not followed.
    evil = {"https://fb.watch/abc/": "http://192.168.1.1/admin"}
    assert sites.expand_short_link("https://fb.watch/abc/", evil.get) == "https://fb.watch/abc/"
    # Not a short link: returned as is, nothing fetched.
    assert sites.expand_short_link("https://www.tiktok.com/@a/video/1", lambda u: pytest.fail("fetched")) == "https://www.tiktok.com/@a/video/1"


def test_redirect_loops_stop():
    loop = {"https://pin.it/a": "https://pin.it/b", "https://pin.it/b": "https://pin.it/a"}
    assert sites.expand_short_link("https://pin.it/a", loop.get) in loop
