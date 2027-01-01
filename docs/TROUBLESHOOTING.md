# Troubleshooting

## First, update

Most problems are a site changing how it serves videos. [yt-dlp](https://github.com/yt-dlp/yt-dlp) usually catches up within days. `start.sh` updates it by itself once a week when it starts; to update right now:

```bash
./start.sh --update
```

## "Couldn't get that video" / "The site changed something"

1. Run `./start.sh --update` and try again.
2. Open the link in a browser where you're **not** logged in. If you can't see the video there, it isn't public.
3. Check that the post has a video (not only photos).

## "The site refused the download" (403)

The server already retries once. If it keeps happening:

- **YouTube:** install Deno once with `brew install deno`, then restart. yt-dlp needs a JavaScript runtime to get YouTube's download addresses reliably.
- Wait a few minutes: sites limit how many videos one connection can fetch.
- Update: `./start.sh --update`.

## Instagram says it wants a login

Instagram sometimes refuses even public reels without a login. You can give Video Saver your **own** browser login:

1. In a browser where you're logged in to Instagram, export cookies for instagram.com as a `cookies.txt` file (Netscape format) with a cookies-export extension.
2. Save it somewhere private, outside this folder (for example `~/Documents/instagram-cookies.txt`).
3. Start with: `VIDEO_SAVER_COOKIES=~/Documents/instagram-cookies.txt ./start.sh`

That file **is your Instagram login**: never share it or commit it. It does not let you see private accounts you don't already follow.

## "TikTok says this post isn't available on its website"

TikTok's page for the post says it's deleted or unavailable (its status code 10204, "status_deleted"). Either the post really was removed, or TikTok shows it in its app but not on its website. That happens with some licensed content, such as sports highlights. Video Saver reads posts the way TikTok's website does, so it can't save those. (yt-dlp calls this "Your IP address is blocked", but it happens from any address.)

## "That video isn't available in your country"

The creator or the site limited where the video can be watched. Video Saver doesn't get around that.

## My phone can't open the page

- The phone and the Mac must be on the **same Wi-Fi** (not the phone's mobile data, and not a guest network that keeps devices apart).
- Use the **"On your phone"** link or QR code, not `localhost` (which means "this device").
- When macOS asked whether Python may accept incoming connections, you need to have chosen **Allow**. To change it: **System Settings › Network › Firewall › Options**, and allow Python.
- The Mac's address can change when it reconnects to Wi-Fi. Restart `./start.sh` and scan the new QR code.
- The Terminal window must stay open, and the Mac must be awake.

## "Not connected" / "That key didn't work"

The page needs the API key. Open the link the Terminal printed (it ends in `#key=...`), or paste the key from `server/.env`. If you deleted `server/.env`, a new key was created: use the new link.

## "Too many wrong keys"

After 10 wrong keys, your address is locked out for 15 minutes. Wait, then open your link with the key again (from the Terminal, or `grep "From anywhere" ~/Library/Logs/VideoSaver.log`).

## The "from anywhere" link doesn't load

- The Mac must be on, awake and online. Check `tailscale funnel status`.
- If you turned on `--autostart`, check the server is running: `curl -s localhost:8000/api/health`. Its messages are in `~/Library/Logs/VideoSaver.log`.
- See [GO-LIVE.md](GO-LIVE.md) for the full setup.

## The video won't play on my iPhone or in QuickTime

You probably picked **Max**, which for YouTube 1440p/4K uses VP9 or AV1. Download again with **Best**, or play the file in VLC or a browser.

## Live streams

A live stream has no end, so it can't be saved. Try again after the stream is over.

## The download is slow

The speed depends on the site and your internet. Up to two downloads run at the same time; more wait their turn. Very long YouTube videos in Max quality can be several GB. The limit is 2 GB per file; change it with `VIDEO_SAVER_MAX_MB`.

## "Video Saver needs Python 3.10 or newer"

macOS's built-in `python3` is sometimes 3.9. Install a newer one with `brew install python` (or from [python.org](https://www.python.org/downloads/)), then run `./start.sh` again.

## Start over

Delete the setup and let `./start.sh` rebuild it:

```bash
rm -rf server/.venv
./start.sh
```

To get a new API key, also delete `server/.env` (every browser will need the new link).
