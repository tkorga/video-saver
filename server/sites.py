"""Which links Video Saver accepts, and how short links (fb.watch, pin.it) are opened.

Only the sites listed here are accepted. That keeps the server from being used to fetch arbitrary
pages on your network, and every site here has a dedicated yt-dlp extractor (checked by the tests).
"""

from __future__ import annotations

import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse


@dataclass(frozen=True)
class Site:
    name: str
    domains: tuple[str, ...]
    example: str  # a link of the right shape, used by the tests and the docs


SITES: tuple[Site, ...] = (
    Site("TikTok", ("tiktok.com",), "https://www.tiktok.com/@user/video/7106594312292453675"),
    Site("Instagram", ("instagram.com", "instagr.am"), "https://www.instagram.com/reel/Cabc123def/"),
    Site("YouTube", ("youtube.com", "youtu.be"), "https://www.youtube.com/shorts/abcdefghijk"),
    Site("X (Twitter)", ("x.com", "twitter.com"), "https://x.com/user/status/1234567890123456789"),
    Site("Facebook", ("facebook.com", "fb.watch", "fb.com"), "https://www.facebook.com/reel/1234567890"),
    Site("Reddit", ("reddit.com", "redd.it"), "https://www.reddit.com/r/videos/comments/abc123/title/"),
    Site("Pinterest", ("pinterest.com", "pin.it"), "https://www.pinterest.com/pin/1234567890/"),
    Site("Snapchat", ("snapchat.com",), "https://www.snapchat.com/spotlight/W7_EDlXWTBiXAEEniNoMPwAAYYWtidGhudGZpAX1TKn0JAX1TKnXJAAAAAA"),
    Site("LinkedIn", ("linkedin.com",), "https://www.linkedin.com/posts/user_activity-7000000000000000000-abcd"),
    Site("Vimeo", ("vimeo.com",), "https://vimeo.com/76979871"),
    Site("Twitch clips", ("twitch.tv",), "https://clips.twitch.tv/SomeClipName"),
    Site("Dailymotion", ("dailymotion.com", "dai.ly"), "https://www.dailymotion.com/video/x8abc12"),
    Site("Bluesky", ("bsky.app",), "https://bsky.app/profile/user.bsky.social/post/3kabc123def"),
    Site("Tumblr", ("tumblr.com",), "https://www.tumblr.com/user/123456789012/title"),
    Site("Rumble", ("rumble.com",), "https://rumble.com/v1abcde-title.html"),
    Site("Bilibili", ("bilibili.com", "b23.tv"), "https://www.bilibili.com/video/BV1xx411c7mD"),
    Site("VK", ("vk.com", "vkvideo.ru"), "https://vk.com/video-12345_67890"),
    Site("Douyin", ("douyin.com",), "https://www.douyin.com/video/6961737553342991651"),
)

# Short-link hosts that only redirect to a post on one of the sites above. They're opened here,
# following redirects by hand, so the server never follows a redirect off the list.
SHORTENERS = ("fb.watch", "pin.it", "b23.tv", "dai.ly")
MAX_REDIRECTS = 5


def _host(url: str) -> str | None:
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    return parsed.hostname.lower().rstrip(".")


def _matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def site_for(url: str) -> str | None:
    """The site's name if the link is on one of the supported sites, else None."""
    host = _host(url)
    if not host:
        return None
    for site in SITES:
        if any(_matches(host, d) for d in site.domains):
            return site.name
    return None


def is_short_link(url: str) -> bool:
    host = _host(url)
    return bool(host) and any(_matches(host, d) for d in SHORTENERS)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # report the redirect instead of following it
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def _next_location(url: str) -> str | None:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}, method="GET")
    try:
        with _opener.open(request, timeout=10):
            return None  # no redirect: this is the final page
    except urllib.error.HTTPError as err:
        if 300 <= err.code < 400 and err.headers.get("Location"):
            return urljoin(url, err.headers["Location"])
        return None


def expand_short_link(url: str, next_location=_next_location) -> str:
    """Follow a short link to the post it points at. Stops if a redirect leaves the supported sites."""
    for _ in range(MAX_REDIRECTS):
        if not is_short_link(url):
            return url
        target = next_location(url)
        if not target or not site_for(target):
            return url
        url = target
    return url
