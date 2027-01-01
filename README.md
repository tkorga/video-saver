# Video Saver

**Paste a link from a social site and save the video in the best quality, without a watermark.**

**Website and demo: [tkorga.github.io/video-saver](https://tkorga.github.io/video-saver/)** · [Install](#start-it-mac)

Video Saver runs on your Mac and gives you a simple web page that works on the Mac and on your phone (over your home Wi-Fi). No ads, no accounts, no uploading your links to someone else's server.

<p align="center">
  <img src="docs/screenshots/desktop.png" alt="Video Saver on a Mac: a YouTube link with Best 1080p, Max 2160p, 720p and Audio choices" width="560"><br>
  <img src="docs/screenshots/phone-light.png" alt="Video Saver on a phone, light mode" width="250">
  <img src="docs/screenshots/phone-dark-saved.png" alt="Video Saver on a phone in dark mode after a download" width="250">
</p>

## What it does

- **Works with 18 sites:** TikTok, Instagram, YouTube (including Shorts), X (Twitter), Facebook, Reddit, Pinterest, Snapchat, LinkedIn, Vimeo, Twitch clips, Dailymotion, Bluesky, Tumblr, Rumble, Bilibili, VK and Douyin.
- **No watermark.** TikTok offers a copy with its logo burned in; Video Saver always takes the clean original instead. ([How](docs/HOW-IT-WORKS.md#no-watermark))
- **Best quality that still plays everywhere.** Full 1080p from TikTok, up to 1080p60 from YouTube, as an MP4 that opens in iPhone Photos, QuickTime, Windows and every browser. Want YouTube's 4K? Pick **Max**.
- **Audio only**, as an M4A, when you just want the sound.
- **One link is all you need.** Paste the link (or the whole "Check this out https://..." message from the share sheet); Video Saver finds it, shows a preview, and downloads with a progress bar.
- **Private.** Everything happens on your Mac. Other devices on your Wi-Fi can't use it without your key.

## Start it (Mac)

You need **Python 3.10 or newer** (check with `python3 --version`; if it's older, `brew install python`).

```bash
git clone https://github.com/tkorga/video-saver.git
cd video-saver
./start.sh
```

The first run sets itself up (about a minute). Then the page opens in your browser and the Terminal shows:

```
  Video Saver is running.

  On this Mac:            http://localhost:8000/#key=...
  On your phone (Wi-Fi):  http://192.168.1.20:8000/#key=...

  Or scan this with your phone's camera:
  [QR code]
```

Keep that Terminal window open while you use it; press **Ctrl+C** to stop. Next time, just run `./start.sh` again. To check on it any time (is it running, which version, and your links): `./start.sh --status`.

**Recommended once:** `brew install deno`. YouTube works best when yt-dlp has a JavaScript runtime (Deno), and `start.sh` reminds you until it's installed.

The first time, macOS may ask whether Python can accept incoming connections. Choose **Allow** so your phone can reach it.

## Use it

1. Copy a link: in the app, tap **Share › Copy link**.
2. Paste it into the box and press **Get video** (pasting starts it automatically).
3. Pick a quality and press **Download video**.

| Choice | What you get |
|---|---|
| **Best** (default) | The highest quality that plays everywhere: H.264 or HEVC video with AAC audio, in an MP4. |
| **Max** | The highest resolution the site has (e.g. YouTube 4K). It may be VP9 or AV1, which older QuickTime/Photos can't open (VLC and browsers can). Only shown when it's better than Best. |
| **720p** | A smaller file that still looks sharp on a phone. Only shown when Best is bigger than 720p. |
| **Audio** | Just the sound, as an M4A. |

The page remembers the quality you picked last, and lists your **recent downloads** (in this browser only) so you can get one again with a tap.

### On your iPhone or Android phone

Scan the QR code from the Terminal (or open the "On your phone" link). The phone must be on the same Wi-Fi as the Mac.

- **iPhone:** on the `https://` link from [Use it from anywhere](docs/GO-LIVE.md), tap **Save to Photos** when it's ready, then **Save Video** in the share sheet. (On the plain Wi-Fi `http://` link, iPhone doesn't allow that: the video goes to **Files › Downloads**; open it, tap **Share**, then **Save Video**.) Tip: in Safari, tap **Share › Add to Home Screen** to get a Video Saver icon.
- **Android:** the download goes to your **Downloads** folder and shows up in your gallery app.

### From anywhere (optional)

Want it on mobile data or away from home? Give it a permanent `https://` link with Tailscale Funnel (free), and have it start whenever you log in: **[docs/GO-LIVE.md](docs/GO-LIVE.md)**. It still runs on your Mac, and only devices with your key can download.

### Shortcuts (optional)

- **Mac bookmark:** make a bookmark with this as its address, then click it on any video page to open Video Saver with that video:
  `javascript:location='http://localhost:8000/?url='+encodeURIComponent(location.href)`
- **iPhone share sheet:** in the Shortcuts app, make a shortcut that receives **URLs** from the Share Sheet, runs **URL Encode** on the Shortcut Input, then **Open URLs** with `http://YOUR-MAC-ADDRESS:8000/?url=` followed by the encoded text. Now **Share › Video Saver** in TikTok or Instagram opens it straight away.

## When something doesn't work

Sites change all the time, and [yt-dlp](https://github.com/yt-dlp/yt-dlp) (the engine underneath) usually catches up within days. **First try:**

```bash
./start.sh --update
```

More fixes, including Instagram asking for a login and the phone not connecting: **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)**.

## Documentation

| | |
|---|---|
| [How it works](docs/HOW-IT-WORKS.md) | The pieces, how a download happens, no-watermark and quality choices, security |
| [Use it from anywhere](docs/GO-LIVE.md) | A permanent https link, starting at login |
| [API](docs/API.md) | The JSON API the page uses (for scripts and the iPhone app) |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Common problems and fixes |
| [iPhone app](docs/IPHONE-APP.md) | The optional native app that saves straight to Photos |
| [Development](docs/DEVELOPMENT.md) | Project layout, running the tests, adding a site, the website |
| [Changelog](CHANGELOG.md) | What changed in each version |

## Use it responsibly

Video Saver is for saving **your own videos**, videos you have permission to keep, and clips for personal offline viewing. Most sites' terms don't allow downloading, and videos belong to the people who made them: don't repost someone else's work without permission, and credit creators. Video Saver only works with public posts; it never gets around private accounts, logins or paywalls.

## License

[MIT](LICENSE). Video Saver is built on [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense), [FastAPI](https://fastapi.tiangolo.com/) (MIT) and [FFmpeg](https://ffmpeg.org/) (LGPL/GPL), bundled by [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) (BSD).
