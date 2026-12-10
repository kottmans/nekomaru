"""Zerochan entries, resolved through its read-only JSON API (T-016).

Zerochan's rules require a User-Agent naming the project and a Zerochan
username, so links are refused until url_import.sites.zerochan.username is
configured. Its API gives tag names without types. Its ``hash`` field is the
MD5 of the full file (checked on 2026-12-10), so it is verified.
"""

import json
import re
import urllib.parse
from typing import Optional

from szurubooru import config
from szurubooru.func import fetch
from szurubooru.func.sources import base

SITE = "zerochan"
NAME = "Zerochan"
HOSTS = ("www.zerochan.net", "zerochan.net")
# zerochan.net only redirects here, and API requests follow no redirects.
ORIGIN = "https://www.zerochan.net"
INTERVAL = 1.0
API_MAX_BYTES = 2 * 1024 * 1024
MD5 = re.compile(r"[0-9a-f]{32}")
DIGITS = re.compile(r"[0-9]+")


def _username() -> Optional[str]:
    settings = ((config.config or {}).get("url_import") or {}).get("sites")
    value = ((settings or {}).get(SITE) or {}).get("username")
    return value.strip() if isinstance(value, str) and value.strip() else None


def configured() -> bool:
    return _username() is not None


def recognize(
    target: fetch.Target, parts: urllib.parse.SplitResult
) -> Optional[base.Recognized]:
    if target.host not in HOSTS or parts.port is not None:
        return None
    segment = parts.path.strip("/")
    # Entries are /<id>; other single-segment paths are tag pages.
    if "/" in segment or not DIGITS.fullmatch(segment):
        return None
    if not base.POST_ID.fullmatch(segment):
        raise base.InvalidPostUrlError(NAME)
    return base.Recognized(
        site=SITE,
        site_name=NAME,
        origin=ORIGIN,
        post_id=int(segment),
        page_url="%s/%s" % (ORIGIN, segment),
    )


def resolve(recognized: base.Recognized, request) -> base.ResolvedPost:
    post_id = recognized.post_id
    username = _username()
    if username is None:
        raise base.SiteNotConfiguredError(NAME)
    try:
        result = request(
            SITE,
            INTERVAL,
            "%s/%d?json" % (ORIGIN, post_id),
            headers={"Accept": "application/json"},
            user_agent="Nekomaru - %s" % username,
            max_bytes=API_MAX_BYTES,
            post_id=post_id,
            site_name=NAME,
        )
    except fetch.DownloadHTTPError as ex:
        if ex.status == 404:
            raise base.PostNotFoundError(NAME, post_id) from None
        if ex.status in (401, 403):
            raise base.SiteRefusedError(NAME, post_id) from None
        raise base.SiteAnswerError(NAME, post_id) from None
    try:
        entry = json.loads(result.content.decode("utf-8"))
    except (UnicodeError, ValueError):
        raise base.SiteAnswerError(NAME, post_id) from None
    if not isinstance(entry, dict) or entry.get("id") != post_id:
        raise base.SiteAnswerError(NAME, post_id)
    full = entry.get("full")
    if not isinstance(full, str) or not full:
        raise base.PostRestrictedError(NAME, post_id)
    names = entry.get("tags")
    tags = [
        (name, None)
        for name in (names if isinstance(names, list) else [])
        if isinstance(name, str) and name.strip()
    ]
    md5 = entry.get("hash")
    return base.ResolvedPost(
        site=SITE,
        site_name=NAME,
        post_id=post_id,
        page_url=recognized.page_url,
        media_url=full,
        md5=md5 if isinstance(md5, str) and MD5.fullmatch(md5) else None,
        tags=tags,
    )
