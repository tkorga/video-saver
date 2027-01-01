# API

The web page and the iPhone app both use this JSON API. You can use it from scripts too.

- **Base address:** `http://localhost:8000` on the Mac, or `http://<mac-address>:8000` from another device.
- **Key:** send the API key from `server/.env` in an `X-API-Key` header on every call except `/api/health` and the file download.
- **Errors** come back as `{"detail": "a sentence you can show to a person"}` with these status codes:

| Status | Meaning |
|---|---|
| `400` | Not a supported site, or an unknown quality |
| `401` | Missing or wrong API key |
| `404` | Unknown or expired download |
| `409` | Download not finished yet |
| `422` | The site wouldn't give the video (private, removed, live, too large, login needed...) |
| `429` | Too many wrong keys from your address (wait 15 minutes), or too many downloads at once |

Qualities are `best` (default), `max`, `720p` and `audio` ([what each means](HOW-IT-WORKS.md#quality-choices)).

## `GET /api/health`

No key needed. Is the server up, and what does it support?

```json
{
  "ok": true,
  "version": "2.4.0",
  "sites": ["TikTok", "Instagram", "YouTube", "X (Twitter)", "..."],
  "qualities": ["best", "max", "720p", "audio"]
}
```

## `POST /api/info`

Read a post without downloading it.

```bash
curl -s -X POST http://localhost:8000/api/info \
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"url": "https://www.youtube.com/watch?v=aqz-KE-bpKQ"}'
```

```json
{
  "site": "YouTube",
  "title": "Big Buck Bunny 60fps 4K - Official Blender Foundation Short Film",
  "uploader": "Blender",
  "duration": 635,
  "thumbnail": "https://i.ytimg.com/vi/aqz-KE-bpKQ/maxresdefault.jpg",
  "url": "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
  "qualities": {
    "best": "1080p · 60fps",
    "max": "2160p · 60fps",
    "720p": "720p · 60fps",
    "audio": "Audio (M4A)"
  }
}
```

`qualities` says what each choice would give for this post. `duration` is in seconds and may be `null`.

## `POST /api/jobs`

Start a download in the background. Returns `202` right away.

```bash
curl -s -X POST http://localhost:8000/api/jobs \
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"url": "https://www.tiktok.com/@user/video/123", "quality": "best"}'
```

The response is a job, as below.

## `GET /api/jobs/{id}`

How a download is going. Ask about once a second.

```json
{
  "id": "tNsoURrlkYbnH5DQy0PSUA",
  "site": "TikTok",
  "quality": "best",
  "title": "how many frogs did you find?",
  "status": "done",
  "progress": 1.0,
  "speed": 20800796.1,
  "eta": 0,
  "error": "",
  "filename": "how many frogs did you find.mp4",
  "size": 3360445,
  "file": "/api/jobs/tNsoURrlkYbnH5DQy0PSUA/file"
}
```

- `status`: `queued`, then `downloading`, then `finishing` (joining video and audio), then `done` or `error`.
- `progress`: from `0` to `1`, counting video and audio together.
- `speed` (bytes per second) and `eta` (seconds) are only there while downloading.
- `error`: a sentence explaining what went wrong, when `status` is `error`.
- `file`: where to get the result, once `status` is `done`.

## `GET /api/jobs/{id}/file`

No key needed: the job id is a long random secret. Returns the file (`video/mp4` or `audio/mp4`) with a `Content-Disposition` filename, so a browser saves it as a download. Finished files are kept for 30 minutes.

## `POST /api/download`

Download and get the file back in **one** request, with no progress. The iPhone app uses this.

```bash
curl -s -X POST http://localhost:8000/api/download \
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"url": "https://www.instagram.com/reel/abc/", "quality": "best"}' \
  -OJ
```

`-OJ` saves it under the filename the server suggests.

## A small script

Download a list of links (one per line in `links.txt`) with the best quality:

```bash
KEY=$(grep VIDEO_SAVER_KEY server/.env | cut -d= -f2)
while read -r link; do
  curl -s -X POST http://localhost:8000/api/download \
    -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
    -d "{\"url\": \"$link\"}" -OJ
done < links.txt
```
