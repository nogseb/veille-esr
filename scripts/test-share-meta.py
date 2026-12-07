#!/usr/bin/env python3
"""Vérifie les métadonnées de partage (Open Graph, cartes Twitter/X) et les vignettes de chaque page."""
import json
import re
import struct
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
DATA = json.loads((ROOT / "content" / "editions.json").read_text(encoding="utf-8"))
BASE = DATA["site"]["url"]
TBS_ALONE = re.compile(r"\bTBS\b(?! Education)")


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}
        self.canonical = None
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "meta":
            key = values.get("property") or values.get("name")
            if key:
                assert key not in self.meta, f"duplicate meta {key}"
                self.meta[key] = values.get("content") or ""
        if tag == "link" and values.get("rel") == "canonical":
            self.canonical = values.get("href")
        self._in_title = tag == "title"

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def png_size(path):
    header = path.read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not a PNG"
    return struct.unpack(">II", header[16:24])


def check_page(path, edition=None):
    head = Head()
    head.feed(path.read_text(encoding="utf-8"))
    meta = head.meta
    where = path.relative_to(DIST)
    for key in ("og:locale", "og:type", "og:site_name", "og:title", "og:description", "og:url", "og:image",
                "og:image:type", "og:image:width", "og:image:height", "og:image:alt", "twitter:card",
                "twitter:title", "twitter:description", "twitter:image", "twitter:image:alt", "description"):
        assert meta.get(key), f"{where}: missing {key}"
    assert meta["og:locale"] == "fr_FR"
    assert meta["og:url"] == head.canonical, f"{where}: og:url differs from canonical"
    assert meta["twitter:card"] == "summary_large_image"
    for og, tw in (("og:title", "twitter:title"), ("og:description", "twitter:description"),
                   ("og:image", "twitter:image"), ("og:image:alt", "twitter:image:alt")):
        assert meta[og] == meta[tw], f"{where}: {og} and {tw} differ"
    assert len(meta["og:title"]) <= 95, f"{where}: og:title too long"
    assert 60 <= len(meta["og:description"]) <= 300, f"{where}: og:description length"
    assert len(meta["og:image:alt"]) <= 420, f"{where}: image alt too long for X"
    for key in ("og:title", "og:description", "og:image:alt", "og:site_name", "description"):
        assert not TBS_ALONE.search(meta[key]), f"{where}: « TBS » alone in {key}"
    assert not TBS_ALONE.search(head.title), f"{where}: « TBS » alone in title"
    image_url = meta["og:image"]
    assert image_url.startswith(BASE + "assets/"), f"{where}: og:image must be absolute under {BASE}"
    image = DIST / urlsplit(image_url).path.replace("/veille-esr/", "", 1)
    assert image.is_file(), f"{where}: missing {image}"
    size = png_size(image)
    assert size == (int(meta["og:image:width"]), int(meta["og:image:height"])) == (1200, 630), f"{where}: image size {size}"
    assert image.stat().st_size < 300_000, f"{where}: image heavier than 300 kB"
    if edition:
        assert meta["og:type"] == "article"
        assert meta["article:published_time"] == edition["date"]
        assert urlsplit(image_url).path.endswith(f'/assets/social/{edition["id"]}.png')
        assert edition["featuredTitle"] in meta["og:description"]
        assert meta["description"] == meta["og:description"]
    else:
        assert meta["og:type"] == "website"
        assert "article:published_time" not in meta


for route in ("", "archives/", "axes/", "methode/", "sources/"):
    check_page(DIST / route / "index.html")
for item in DATA["editions"]:
    check_page(DIST / "editions" / item["id"] / "index.html", item)
print(f'PASS: share metadata, 1200 × 630 thumbnails and article dates for 5 pages and {len(DATA["editions"])} editions.')
