"""Konachan post pages, resolved through its Moebooru JSON API (T-031).

konachan.net is Konachan's safe-mode host: its API leaves out every post not
rated safe, as its pages do. So each link is asked at the host it names, and
a konachan.net link to another post is "not found or not visible". The two
hosts share one operator, so they share one limiter key.
"""

import urllib.parse
from typing import Optional

from szurubooru.func import fetch
from szurubooru.func.sources import base, moebooru

SITE = "konachan"
NAME = "Konachan"
ORIGINS = {
    "konachan.com": "https://konachan.com",
    "www.konachan.com": "https://konachan.com",
    "konachan.net": "https://konachan.net",
    "www.konachan.net": "https://konachan.net",
}
HOSTS = tuple(ORIGINS)
INTERVAL = 1.0


def recognize(
    target: fetch.Target, parts: urllib.parse.SplitResult
) -> Optional[base.Recognized]:
    return moebooru.recognize(
        target, parts, site=SITE, name=NAME, origins=ORIGINS
    )


def resolve(recognized: base.Recognized, request) -> base.ResolvedPost:
    return moebooru.resolve(recognized, request, interval=INTERVAL)
