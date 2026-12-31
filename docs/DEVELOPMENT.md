# Development

## Layout

```
video-saver/
├── start.sh                 set up and start (./start.sh --update updates yt-dlp)
├── server/
│   ├── app.py               FastAPI server: API, background downloads, startup banner
│   ├── sites.py             supported sites, domain checks, short links
│   ├── formats.py           quality choices -> yt-dlp format selection
│   ├── static/              the web page (plain HTML, CSS, JS; no build step)
│   ├── tests/               pytest, fully offline
│   ├── requirements.txt     what the server needs
│   └── requirements-dev.txt + pytest and httpx for the tests
├── ios/                     optional SwiftUI iPhone app (XcodeGen project.yml)
└── docs/                    these documents and the screenshots
```

Not committed (see `.gitignore`): `server/.venv/`, `server/.env` (your API key), cookies files and the generated Xcode project.

## Run the tests

```bash
cd server
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

The tests never touch the network: yt-dlp is replaced with a fake that behaves the same way. They cover:

- **sites:** which links are accepted (including look-alike domains and non-web links), that every supported site has its own yt-dlp extractor, and that short links never redirect off the list.
- **formats:** using real format lists from TikTok and YouTube: the watermarked TikTok copy is never chosen, Best/Max/720p/Audio pick the right streams, and vertical videos are sized by their short side.
- **API:** the key is required, background jobs report progress and produce a file, audio gives M4A, errors read well, live streams are refused, a refused download is retried once, old files are deleted, and filenames are safe (including non-Latin titles).

GitHub Actions runs them on every push and pull request (`.github/workflows/tests.yml`).

## Run the server while developing

```bash
cd server
VIDEO_SAVER_NO_BROWSER=1 .venv/bin/python app.py
```

The page in `server/static/` is served as is, so reload the browser after editing it. Restart the server after editing Python files.

## Add a site

1. Check that yt-dlp has a dedicated extractor for it ([supported sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)).
2. Add a `Site(...)` to `SITES` in `server/sites.py` with its name, domains and an example link.
3. If it has its own short-link domain, add it to `SHORTENERS` too.
4. Run the tests: `test_every_site_has_its_own_extractor` checks the example link is recognised.
5. Try a real public link, and add the site to the list in `README.md`.

## Release checklist

1. Tests pass, and a real download from TikTok and YouTube works.
2. Bump `VERSION` in `server/app.py` and add a section to `CHANGELOG.md`.
3. Retake screenshots if the page changed (use freely licensed videos, such as Blender's open movies).
