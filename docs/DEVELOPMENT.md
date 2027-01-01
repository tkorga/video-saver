# Development

## Layout

```
video-saver/
├── start.sh                 set up and start (--update updates yt-dlp; --autostart on|off)
├── server/
│   ├── app.py               FastAPI server: API, background downloads, startup banner
│   ├── sites.py             supported sites, domain checks, short links
│   ├── formats.py           quality choices -> yt-dlp format selection
│   ├── static/              the web page (plain HTML, CSS, JS; no build step)
│   ├── tests/               pytest, fully offline
│   ├── requirements.txt     what the server needs
│   └── requirements-dev.txt + pytest and httpx for the tests
├── ios/                     optional SwiftUI iPhone app (XcodeGen project.yml)
├── site/                    the GitHub Pages website and demo (build.py, demo/demo.js)
└── docs/                    these documents and the screenshots
```

Not committed (see `.gitignore`): `server/.venv/`, `server/.env` (your API key), cookies files and the generated Xcode project.

## Run the tests

```bash
cd server
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
.venv/bin/ruff check .        # style and likely-bug checks (settings in server/ruff.toml)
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

## The website and demo

[tkorga.github.io/video-saver](https://tkorga.github.io/video-saver/) is built from `site/` by `.github/workflows/pages.yml` on every push to `main`.

- `site/index.html` and `site/site.css`: the project page.
- The demo at `/demo/` is the **real** page from `server/static/`, plus `site/demo/demo.js`, which loads first and answers the page's `/api` calls in the browser with one sample video (*Big Buck Bunny*, CC BY 3.0) and a 5-second clip of it. So the demo always matches the app; nothing is downloaded from any site.
- GitHub Pages can only host fixed files, so it can't run the downloader itself.

Preview it locally:

```bash
python3 site/build.py
python3 -m http.server -d _site 8080   # then open http://localhost:8080/
```

## Release checklist

1. Tests pass, and a real download from TikTok and YouTube works.
2. Bump `VERSION` in `server/app.py` and add a section to `CHANGELOG.md`.
3. Retake screenshots if the page changed (use freely licensed videos, such as Blender's open movies).
