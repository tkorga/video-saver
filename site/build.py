"""Build the GitHub Pages site into _site/ (or the folder given as the first argument).

The demo is the real web page from server/static/ plus site/demo/demo.js, which answers the page's
API calls with sample data, so the demo always matches the real app.

    python3 site/build.py            # then open _site/index.html through a local server:
    python3 -m http.server -d _site 8080
"""

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "_site"

sys.path.insert(0, str(ROOT / "server"))
import sites  # noqa: E402

shutil.rmtree(OUT, ignore_errors=True)
shutil.copytree(ROOT / "server" / "static", OUT / "demo")
shutil.copytree(ROOT / "site" / "demo", OUT / "demo", dirs_exist_ok=True)
shutil.copytree(ROOT / "docs" / "screenshots", OUT / "screenshots")
for name in ("index.html", "site.css"):
    shutil.copy(ROOT / "site" / name, OUT / name)

page = OUT / "demo" / "index.html"
html = page.read_text()
tag = '<script src="app.js"></script>'
if tag not in html:
    sys.exit("server/static/index.html no longer loads app.js the expected way; update site/build.py")
page.write_text(html.replace(tag, '<script src="demo.js"></script>\n  ' + tag).replace("<title>Video Saver</title>", "<title>Video Saver demo</title>"))

(OUT / "demo" / "sites.json").write_text(
    json.dumps({"sites": [{"name": s.name, "domains": list(s.domains)} for s in sites.SITES]}, indent=1)
)
(OUT / ".nojekyll").write_text("")
print(f"Built {OUT}")
