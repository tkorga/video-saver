# How it works

## The pieces

```
 Phone / Mac browser                     Your Mac                                   The site
┌──────────────────┐   your Wi-Fi   ┌───────────────────────────────┐   internet   ┌──────────┐
│  web page        │ ─────────────▶ │  server/app.py  (FastAPI)     │ ───────────▶ │ TikTok,  │
│  (static/)       │ ◀───────────── │   ├─ sites.py    which links  │ ◀─────────── │ YouTube, │
│                  │   MP4 / M4A    │   ├─ formats.py  which copy   │   video      │ ...      │
└──────────────────┘                │   └─ yt-dlp + ffmpeg          │              └──────────┘
 optional iPhone app (ios/) ──────▶ └───────────────────────────────┘
```

- **`server/app.py`**: a small [FastAPI](https://fastapi.tiangolo.com/) server. It serves the web page and a JSON API, runs downloads in the background, and deletes finished files after 30 minutes.
- **`server/sites.py`**: the list of supported sites and their domains, and how short links like `pin.it` are opened.
- **`server/formats.py`**: how each quality choice becomes a yt-dlp format selection (and how the watermarked copy is skipped).
- **[yt-dlp](https://github.com/yt-dlp/yt-dlp)** does the hard part: it knows how each site stores its videos. **FFmpeg** (bundled by `imageio-ffmpeg`) joins separate video and audio streams into one file.
- **`server/static/`**: the web page: plain HTML, CSS and JavaScript, no build step.
- **`ios/`**: an optional SwiftUI iPhone app that uses the same server ([docs/IPHONE-APP.md](IPHONE-APP.md)).

## What happens when you download

1. **You paste a link.** The page pulls the first `https://` link out of whatever you pasted, so a share-sheet message like "Look at this https://vm.tiktok.com/... so good" works.
2. **Preview** (`POST /api/info`). The server checks the link is on a supported site, opens short links, and asks yt-dlp to read the post *without downloading*. It works out what each quality choice would give (for example `Best: 1080p · 60fps`, `Max: 2160p · 60fps`) so the page only offers choices that differ.
3. **Download** (`POST /api/jobs`). The server starts a background job and answers right away with a job id. Up to two downloads run at the same time; more wait their turn.
4. **Progress** (`GET /api/jobs/{id}`). The page asks for progress about once a second. Video and audio often arrive as two separate streams (YouTube), so progress counts both.
5. **Finish.** FFmpeg joins the streams into one MP4 (or extracts the audio to M4A). The page opens `/api/jobs/{id}/file`, which the browser saves like any download. On an iPhone over `https://`, the page instead fetches the file and offers **Save to Photos**, which hands it to the share sheet ([Web Share API](https://developer.mozilla.org/docs/Web/API/Navigator/share)); iPhone only allows that on secure links and right after a tap, which is why the file is fetched first.
6. **Clean up.** Files are kept for 30 minutes (so **Download again** works), then deleted.

The lookup and the download use the **same** yt-dlp session. Some sites (TikTok) only let you fetch the video from the session that read the post; using two sessions gets "403 Forbidden". If a site still refuses (YouTube sometimes does), the job retries once with a fresh session.

## No watermark

When you save a video in the TikTok app, TikTok adds its logo and the creator's name on top. That's a separate copy. TikTok's servers also hold the **original upload** (in several sizes) that the app plays. yt-dlp lists all of them and labels the logo copy `watermarked`.

Every quality choice in [`formats.py`](../server/formats.py) filters with `[format_note!*=?watermark]`, which means "anything whose label doesn't mention a watermark, including copies with no label at all". The logo copy is only used if a post had nothing else, which hasn't been seen in practice.

Checked on a real public TikTok (December 2026): the downloaded file has no TikTok overlay. Logos that are **part of the video itself** (for example a creator who edited their name into the clip, or a repost of a video that already had a watermark) can't be removed, because they're in the picture, not added on top.

Instagram, YouTube, X and the other sites don't add watermarks to the video file, so there's nothing to skip.

## Quality choices

Video sites keep many copies of each video, in different sizes and **codecs** (ways of compressing video). Not every device can play every codec:

| Codec | Plays in iPhone Photos / QuickTime / Windows | Used for |
|---|---|---|
| H.264 (`avc1`) | Yes, everywhere | YouTube up to 1080p, X, Instagram, most sites |
| HEVC (`hvc1`) | Yes (iPhone, Mac, recent Windows) | TikTok's 720p and 1080p |
| VP9, AV1 | Not in older QuickTime/Photos; yes in browsers and VLC | YouTube 1440p and 4K |

- **Best** picks the highest resolution among H.264/HEVC copies, with AAC audio, in an MP4. That's full 1080p from TikTok and up to 1080p60 from YouTube.
- **Max** picks the highest resolution of any codec, so YouTube's 4K (VP9/AV1). The page only offers it when it's better than Best.
- **720p** is Best limited to 720p.
- **Audio** takes the best AAC audio track and saves it as M4A (converting only if the site has no AAC).

Sizes are compared by the **short side**, so a vertical 1080×1920 TikTok counts as 1080p.

## Security and privacy

- **Only on your network.** The server listens on your Mac; nothing goes to a third-party service except the video site itself.
- **API key.** Every API call needs the key in the `X-API-Key` header. It's created on first run (24 random bytes), saved in `server/.env` with permissions `600`, and never committed. The startup link passes it as `#key=...`: the part after `#` is never sent over the network, and the page removes it from the address bar and keeps it in the browser's local storage.
- **Download links.** `/api/jobs/{id}/file` doesn't need the key, so browsers can save it as a normal download. The id is 16 random bytes (a 128-bit secret), and files are deleted after 30 minutes.
- **Only listed sites.** Links must be on a supported site's domain (look-alikes such as `eviltiktok.com` or `tiktok.com.evil.io` are refused). yt-dlp's "generic" extractor, which would fetch any page, is turned off. Short links are followed by hand, one redirect at a time, and only while each step stays on a supported site. Together these stop the server from being used to reach other machines on your network.
- **Wrong keys.** After 10 wrong keys from one address, that address is locked out for 15 minutes. Behind Tailscale Funnel the real address comes in `X-Forwarded-For`, which is only trusted on requests from the Mac itself.
- **Limits.** Files over 2 GB (`VIDEO_SAVER_MAX_MB`) and live streams are refused, and at most 12 downloads can be running or waiting at once.
- **From anywhere.** With [Tailscale Funnel](GO-LIVE.md) the page gets a public `https://` address; the same key rules apply. Responses also carry `nosniff`, `no-referrer` and `DENY` framing headers.
- **Public posts only.** It doesn't get around private accounts, logins or paywalls. The optional cookies file ([Troubleshooting](TROUBLESHOOTING.md#instagram-says-it-wants-a-login)) is only for your own login, when a site asks for one even on public posts.

## Settings

All optional, set as environment variables when starting (for example `PORT=9000 ./start.sh`):

| Variable | Default | What it does |
|---|---|---|
| `PORT` | `8000` | The port the server listens on |
| `VIDEO_SAVER_KEY` | created in `server/.env` | Use a specific API key instead |
| `VIDEO_SAVER_MAX_MB` | `2048` | Largest file allowed, in MB |
| `VIDEO_SAVER_COOKIES` | not set | Path to a `cookies.txt` from your own browser session |
| `VIDEO_SAVER_NO_BROWSER` | not set | Set to `1` to not open the browser on start |
| `VIDEO_SAVER_PUBLIC_URL` | found from Tailscale Funnel | The public address to print at start, if you use something other than Funnel |
| `VIDEO_SAVER_NO_AUTO_UPDATE` | not set | Set to `1` to skip the weekly yt-dlp update at start |
| `VIDEO_SAVER_KEEP_AWAKE` | `1` when started at login | Keep the Mac from going to sleep on its own while running |
