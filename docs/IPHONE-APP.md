# iPhone app (optional)

The web page already works on an iPhone. The native app adds one thing: **Save to Photos** in one tap, instead of going through **Files**. It talks to the same server on your Mac.

Apple doesn't allow downloader apps in the App Store, so you install it yourself from Xcode.

## What you need

- A Mac with **Xcode** (free, from the Mac App Store)
- [XcodeGen](https://github.com/yonaskolb/XcodeGen): `brew install xcodegen`
- An iPhone with iOS 17 or later, and a USB cable
- An Apple ID (a free one works)

## Build and install

```bash
cd ios
xcodegen generate
open VideoSaver.xcodeproj
```

In Xcode:

1. Select the **VideoSaver** target, open **Signing & Capabilities**, and choose your Apple ID as the **Team**. If Xcode says the bundle id is taken, change `io.github.tkorga.videosaver` in `ios/project.yml` to something unique and run `xcodegen generate` again.
2. Plug in your iPhone and choose it as the run destination at the top.
3. Press **Run** (▶).
4. On the iPhone: **Settings › General › VPN & Device Management**, trust your Apple ID. Turn on **Developer Mode** if asked (Settings › Privacy & Security).

With a free Apple ID the app stops opening after **7 days**: plug the phone in and press **Run** again.

## Set it up

1. Start the server on the Mac: `./start.sh`.
2. In the app, open **Settings** and enter:
   - **Server:** the "On your phone" address from the Terminal, without the `#key=...` part (for example `http://192.168.1.20:8000`)
   - **API key:** the part after `#key=` (or the value in `server/.env`)
3. Paste a link, check the preview, and tap **Save to Photos**.

The app uses `POST /api/info` and `POST /api/download` ([API](API.md)) and always downloads in **Best** quality, which always plays in Photos.

## Status

The app compiles with Xcode 27 for iOS 17 and later (checked December 2026). It hasn't been tested on a physical iPhone yet.
