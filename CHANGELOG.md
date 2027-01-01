# Changelog

## 2.4.0 (January 2027)

- **Recent downloads** on the page: your last 8, kept in this browser only. Tap one to get it again; **Clear** removes the list.
- **`./start.sh --status`**: whether it's running, which version, whether it starts at login, and your links.
- **yt-dlp updates itself once a week** when Video Saver starts (turn off with `VIDEO_SAVER_NO_AUTO_UPDATE=1`).

## 2.3.0 (December 2026)

- **Save to Photos in one tap on iPhone.** On the `https://` link, when a video is ready the page shows **Save to Photos**, which opens the share sheet with the video so you tap **Save Video**. No more going through Files. Audio and files over 400 MB still download normally, and **Save to Files** is always there.

## 2.2.1 (December 2026)

- **TikTok:** an honest message for posts TikTok's website calls deleted (status 10204), which yt-dlp reports as "IP address is blocked" and Video Saver used to call "not available in your country". It's usually a removed post, or one TikTok only shows in its app (common with licensed sports clips).
- **TikTok:** installs `curl_cffi`, so yt-dlp can look like a real browser, as TikTok expects.

## 2.2.0 (December 2026)

- **Use it from anywhere:** a guide ([GO-LIVE.md](docs/GO-LIVE.md)) to give your Mac's Video Saver a permanent `https://` link with Tailscale Funnel, for free. The startup message shows that link and its QR code when Funnel is on.
- **Starts at login:** `./start.sh --autostart on|off`. It restarts if it stops, logs to `~/Library/Logs/VideoSaver.log`, and keeps the Mac from idling to sleep while it runs.
- **Safer on the internet:** 10 wrong keys lock an address out for 15 minutes; at most 12 downloads running or waiting; security headers on every response.

## 2.1.0 (December 2026)

- **Website and demo** at [tkorga.github.io/video-saver](https://tkorga.github.io/video-saver/), published by GitHub Actions. The demo runs the real page with a sample video.
- **Size labels use the usual names:** a widescreen film at 1920×818 is called 1080p, not 818p.
- The home-screen shortcut opens the page it was added from.

## 2.0.0 (December 2026)

- **Web page.** Paste a link, see a preview, pick a quality, and download with a progress bar, on the Mac or on a phone over Wi-Fi. Light and dark mode, works at phone width, can be added to the home screen.
- **18 sites** instead of 2: TikTok, Instagram, YouTube, X, Facebook, Reddit, Pinterest, Snapchat, LinkedIn, Vimeo, Twitch clips, Dailymotion, Bluesky, Tumblr, Rumble, Bilibili, VK and Douyin. Short links (`fb.watch`, `pin.it`, `b23.tv`, `dai.ly`) are followed safely.
- **No watermark, better quality.** The watermarked TikTok copy is always skipped; TikTok now comes in full 1080p (the old setting could miss TikTok's HEVC copies). Quality choices: Best, Max (YouTube 4K), 720p and Audio (M4A).
- **Background downloads** with progress (`/api/jobs`); finished files are deleted after 30 minutes.
- **More reliable:** the post is read and downloaded in one session (fixes TikTok "403 Forbidden"); a refused download is retried once; YouTube uses Deno or Node when installed.
- **Safer:** yt-dlp's generic extractor is off, redirects can't leave the supported sites, live streams are refused, files are capped at 2 GB.
- **One-command start:** `./start.sh` sets up Python, prints a link and a QR code for your phone, and opens the page. `./start.sh --update` updates yt-dlp.
- **Docs:** how it works, API, troubleshooting, iPhone app, development. Tests run on GitHub Actions.

## 1.0.0 (November 2026)

- First version: a Mac server (FastAPI + yt-dlp) and a SwiftUI iPhone app that saves TikTok and Instagram videos to Photos.
