# Use it from anywhere

By default Video Saver works on your Mac and on devices on the same Wi-Fi. This guide gives it a permanent `https://` link that works from anywhere (on mobile data, at school, on a friend's Wi-Fi), still running on your own Mac, for free.

It uses **[Tailscale Funnel](https://tailscale.com/kb/1223/funnel)**, which forwards a public `https://...ts.net` address to the server on your Mac. Your Mac doesn't need a fixed IP address and you don't open any ports on your router.

**Only you can download.** The link is public, but every download needs your API key, which each of your devices gets once from your own link. Anyone else sees a "Connect to your Mac" screen. After 10 wrong keys, an address is locked out for 15 minutes.

**It works while your Mac is on and awake.** When it's asleep or off, the link shows an error until it's back.

## Set it up (about 10 minutes, once)

### 1. Install Tailscale and sign in

```bash
brew install --cask tailscale-app
```

(It asks for your Mac password. Or download it from [tailscale.com/download](https://tailscale.com/download).)

Open **Tailscale** from Applications, allow it to add a VPN configuration when macOS asks, and sign in. A free personal account is enough.

The commands below use `tailscale`. The Mac app keeps it inside the app, so make a shortcut for this Terminal window first:

```bash
alias tailscale=/Applications/Tailscale.app/Contents/MacOS/Tailscale
```

### 2. Give this Mac a neutral name

The public link includes your Mac's name, so give it a name that doesn't say who you are:

```bash
tailscale set --hostname=video-saver
```

### 3. Turn on Funnel for Video Saver

```bash
tailscale funnel --bg 8000
```

The first time, it prints a link to turn on HTTPS and Funnel for your account: open it, approve, and run the command again. It then prints your address, like `https://video-saver.tail1a2b3c.ts.net`. `--bg` keeps it on after restarts.

### 4. Start Video Saver when you log in

```bash
./start.sh --autostart on
```

From now on Video Saver starts by itself when you log in, restarts if it ever stops, and keeps the Mac from going to sleep on its own while it runs. (A closed MacBook lid still puts it to sleep unless it's plugged in with an external display.)

macOS doesn't let programs that start at login read your Desktop, Documents or Downloads folders, so this installs a copy of the server in `~/Library/Application Support/VideoSaver` and starts that one. **After you update or change Video Saver** (for example `./start.sh --update`), run `./start.sh --autostart on` again to refresh that copy.

### 5. Connect each of your devices once

Find your link with the key:

```bash
grep "From anywhere" ~/Library/Logs/VideoSaver.log | tail -1
```

Open that link on each device you use (or scan the QR code in the log). The page remembers the key; after that, bookmark or "Add to Home Screen" the plain address without `#key=...`.

## Check it

- `tailscale funnel status` shows the address and that it points to `http://127.0.0.1:8000`.
- Open the address on your phone **with Wi-Fi off**: you should see Video Saver, and downloads should work.

## Turn it off

```bash
./start.sh --autostart off     # Video Saver stops, no longer starts at login, and its login copy is removed
tailscale funnel reset         # the public address stops working
```

## Good to know

- **Your key is the password.** Don't post your `#key=` link. If it leaks, delete `server/.env` and restart (`./start.sh --autostart off` then `on`): a new key is made, and every device needs the new link.
- **Your internet, your address.** Downloads come from your home internet, which video sites treat as an ordinary visitor. Keep it for your own use: sharing your key turns your Mac into a download service for other people, with your address on every request.
- **Speed** depends on your home upload speed, since the file travels from your Mac to your phone.
- **Changing the port:** if you start Video Saver with another `PORT`, run `tailscale funnel --bg <that port>` instead.
