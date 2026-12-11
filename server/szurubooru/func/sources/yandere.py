"""yande.re post pages, resolved through its Moebooru JSON API (T-014).

The shared Moebooru code, with its visibility contract (T-019), is in
moebooru.py.
"""

import urllib.parse
from typing import Optional

from szurubooru.func import fetch
from szurubooru.func.sources import base, moebooru

SITE = "yandere"
NAME = "yande.re"
HOSTS = ("yande.re",)
ORIGIN = "https://yande.re"
INTERVAL = 1.0


def recognize(
    target: fetch.Target, parts: urllib.parse.SplitResult
) -> Optional[base.Recognized]:
    return moebooru.recognize(
        target, parts, site=SITE, name=NAME, origins={"yande.re": ORIGIN}
    )


def resolve(recognized: base.Recognized, request) -> base.ResolvedPost:
    return moebooru.resolve(recognized, request, interval=INTERVAL)
