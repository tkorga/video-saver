# Video Saver

A personal iPhone app that saves TikTok and Instagram videos to Photos.

- **`server/`**: a small Python server on your Mac. It uses [yt-dlp](https://github.com/yt-dlp/yt-dlp) to turn a link into an MP4.
- **`ios/`**: the SwiftUI iPhone app. Paste a link, see a preview, tap **Save to Photos**.

The phone and the Mac must be on the same Wi-Fi. This is a personal tool: Apple doesn't allow apps like this in the App Store, and TikTok's and Instagram's terms forbid downloading. Save your own videos or clips for offline viewing, and don't repost other people's work without permission.

## 1. Start the server (Mac)

```bash
cd server
.venv/bin/python app.py
```

It prints the **Server** address (e.g. `http://192.168.1.136:8000`) and the **API key** to enter in the app.
The key is created on first run and kept in `server/.env` (not committed). The first time, macOS asks whether
Python may accept incoming connections: choose **Allow**.

First-time setup (already done on this Mac):

```bash
cd server
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Run the tests: `.venv/bin/python -m pytest -q` (offline, no downloads).

**When a site stops working**, update yt-dlp first: `.venv/bin/pip install -U yt-dlp`.

## 2. Install the app (iPhone)

Needs Xcode (Mac App Store) and [XcodeGen](https://github.com/yonaskolb/XcodeGen) (`brew install xcodegen`).

```bash
cd ios
xcodegen generate
open VideoSaver.xcodeproj
```

In Xcode: select the **VideoSaver** target > **Signing & Capabilities** > choose your Apple ID as the Team.
Plug in your iPhone, pick it as the run destination, and press Run. On the phone, allow the developer in
**Settings > General > VPN & Device Management**, and turn on **Developer Mode** if asked.

With a free Apple ID the app stops opening after 7 days; press Run in Xcode again to reinstall.

## Optional: Instagram asks for a login

Instagram sometimes refuses even public reels without a login. You can export a `cookies.txt` from your
**own** browser session and start the server with `VIDEO_SAVER_COOKIES=/path/to/cookies.txt`. Keep that file
private; it is your Instagram login.
