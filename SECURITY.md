# Security

Video Saver runs on your own Mac. This page explains what protects it and how to report a problem.

## What protects your copy

- **Your API key.** Every download needs the key from `server/.env` (created on first run, 24 random bytes, readable only by you). The links the server prints carry it after `#key=`, which browsers never send over the network. Treat those links like a password.
- **Wrong-key lockout.** After 10 wrong keys, an address is locked out for 15 minutes.
- **Only supported sites.** Links must be on one of the listed sites; yt-dlp's generic extractor is off, and short links are followed only while they stay on the list. The server can't be used to reach other machines on your network.
- **Limits.** At most 12 downloads running or waiting, 2 GB per file, no live streams. Finished files are deleted after 30 minutes.
- **Public link (optional).** With [Tailscale Funnel](docs/GO-LIVE.md) the page is reachable from anywhere over `https://`, with the same key rules.

More detail: [How it works › Security and privacy](docs/HOW-IT-WORKS.md#security-and-privacy).

## If your key leaks

Delete `server/.env` and start Video Saver again (if it starts at login: `./start.sh --autostart off`, then `on`). A new key is made; every device needs the new link.

## Reporting a problem

Please report security problems privately through GitHub's **Security › Report a vulnerability** on this repository, not in a public issue. Include what you found and how to reproduce it. You'll get an answer as soon as possible; this is a personal project, so there's no bounty.

## Supported versions

Only the latest version on `main` gets fixes.
