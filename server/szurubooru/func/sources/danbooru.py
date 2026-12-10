"""Danbooru and Safebooru post pages, resolved through Danbooru's JSON API."""

import base64
import json
import re
import urllib.parse
from typing import List, Optional, Tuple

from szurubooru import config
from szurubooru.func import fetch
from szurubooru.func.sources import base

SITE = "danbooru"
NAME = "Danbooru"
HOSTS = ("danbooru.donmai.us", "safebooru.donmai.us")
INTERVAL = 0.5
API_MAX_BYTES = 2 * 1024 * 1024
TAG_FIELDS = (
    ("tag_string_general", "general"),
    ("tag_string_artist", "artist"),
    ("tag_string_copyright", "copyright"),
    ("tag_string_character", "character"),
    ("tag_string_meta", "meta"),
)
MD5 = re.compile(r"[0-9a-f]{32}")


def recognize(
    target: fetch.Target, parts: urllib.parse.SplitResult
) -> Optional[base.Recognized]:
    if target.host not in HOSTS or parts.port is not None:
        return None
    path = parts.path
    if not path.startswith("/posts/"):
        return None
    post_id = path[len("/posts/") :]
    if post_id.endswith("/"):
        post_id = post_id[:-1]
    if not base.POST_ID.fullmatch(post_id):
        raise base.InvalidPostUrlError(NAME)
    origin = "https://" + target.host
    return base.Recognized(
        site=SITE,
        # Errors name the origin that was asked.
        site_name="Safebooru" if target.host == HOSTS[1] else NAME,
        origin=origin,
        post_id=int(post_id),
        page_url="%s/posts/%s" % (origin, post_id),
    )


def _credentials() -> Optional[dict]:
    settings = ((config.config or {}).get("url_import") or {}).get("sites")
    site = (settings or {}).get(SITE) or {}
    login, api_key = site.get("login"), site.get("api_key")
    if not login or not api_key:
        return None
    token = base64.b64encode(("%s:%s" % (login, api_key)).encode()).decode()
    return {"Authorization": "Basic " + token}


def _tags(post: dict) -> List[Tuple[str, Optional[str]]]:
    tags = []
    for key, tag_type in TAG_FIELDS:
        value = post.get(key)
        if isinstance(value, str):
            tags.extend((name, tag_type) for name in value.split())
    return tags


def resolve(recognized: base.Recognized, request) -> base.ResolvedPost:
    """Ask the API at the submitted origin; never substitute another file."""
    post_id = recognized.post_id
    name = recognized.site_name
    try:
        result = request(
            SITE,
            INTERVAL,
            "%s/posts/%d.json" % (recognized.origin, post_id),
            headers={"Accept": "application/json"},
            credential_headers=_credentials(),
            credential_origin=recognized.origin,
            max_bytes=API_MAX_BYTES,
            post_id=post_id,
            site_name=name,
        )
    except fetch.DownloadHTTPError as ex:
        if ex.status == 404:
            raise base.PostNotFoundError(name, post_id) from None
        if ex.status in (401, 403):
            raise base.SiteRefusedError(name, post_id) from None
        raise base.SiteAnswerError(name, post_id) from None
    try:
        post = json.loads(result.content.decode("utf-8"))
    except (UnicodeError, ValueError):
        raise base.SiteAnswerError(name, post_id) from None
    if not isinstance(post, dict) or post.get("id") != post_id:
        raise base.SiteAnswerError(name, post_id)
    if post.get("is_deleted") is True:
        raise base.PostDeletedError(name, post_id)
    file_url = post.get("file_url")
    if post.get("is_banned") is True or not isinstance(file_url, str):
        raise base.PostRestrictedError(name, post_id)
    if not file_url:
        raise base.PostRestrictedError(name, post_id)
    md5 = post.get("md5")
    return base.ResolvedPost(
        site=SITE,
        site_name=name,
        post_id=post_id,
        page_url=recognized.page_url,
        media_url=file_url,
        md5=md5 if isinstance(md5, str) and MD5.fullmatch(md5) else None,
        tags=_tags(post),
    )
