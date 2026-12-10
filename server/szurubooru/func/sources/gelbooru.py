"""Gelbooru posts, resolved through its API with an account's key (T-015).

Gelbooru refuses API requests without an account's API key and user ID, which
its documentation passes in the query string; links are refused until
url_import.sites.gelbooru is configured. Tag types come from tag requests of
at most 100 names each; a type that cannot be had is None. The response
format and type codes follow Gelbooru's documentation and are to be verified
with an account.
"""

import json
import re
import urllib.parse
from typing import Dict, List, Optional, Tuple

from szurubooru import config
from szurubooru.func import fetch
from szurubooru.func.sources import base

SITE = "gelbooru"
NAME = "Gelbooru"
HOSTS = ("gelbooru.com",)
ORIGIN = "https://gelbooru.com"
INTERVAL = 1.0
API_MAX_BYTES = 4 * 1024 * 1024
TAG_BATCH = 100
MAX_QUERY_LENGTH = 1800
MD5 = re.compile(r"[0-9a-f]{32}")
# Gelbooru's documented tag type codes.
TYPE_CODES = {
    0: "general",
    1: "artist",
    3: "copyright",
    4: "character",
    5: "meta",
}


def _credentials() -> Optional[Dict[str, str]]:
    settings = ((config.config or {}).get("url_import") or {}).get("sites")
    site = (settings or {}).get(SITE) or {}
    user_id, api_key = site.get("user_id"), site.get("api_key")
    if not user_id or not api_key:
        return None
    return {"user_id": str(user_id), "api_key": str(api_key)}


def configured() -> bool:
    return _credentials() is not None


def recognize(
    target: fetch.Target, parts: urllib.parse.SplitResult
) -> Optional[base.Recognized]:
    if target.host not in HOSTS or parts.port is not None:
        return None
    if parts.path != "/index.php":
        return None
    query = urllib.parse.parse_qs(parts.query, keep_blank_values=True)
    if query.get("page") != ["post"] or query.get("s") != ["view"]:
        if "post" in query.get("page", []) and "view" in query.get("s", []):
            raise base.InvalidPostUrlError(NAME)
        return None
    ids = query.get("id", [])
    if len(ids) != 1 or not base.POST_ID.fullmatch(ids[0]):
        raise base.InvalidPostUrlError(NAME)
    return base.Recognized(
        site=SITE,
        site_name=NAME,
        origin=ORIGIN,
        post_id=int(ids[0]),
        page_url="%s/index.php?page=post&s=view&id=%s" % (ORIGIN, ids[0]),
    )


def _api_url(params: Dict[str, str], credentials: Dict[str, str]) -> str:
    query = dict(params)
    query.update(credentials)
    return "%s/index.php?%s" % (ORIGIN, urllib.parse.urlencode(query))


def _batches(names: List[str]) -> List[List[str]]:
    batches: List[List[str]] = []
    current: List[str] = []
    length = 0
    for name in names:
        encoded = len(urllib.parse.quote(name)) + 1
        if current and (
            len(current) >= TAG_BATCH or length + encoded > MAX_QUERY_LENGTH
        ):
            batches.append(current)
            current, length = [], 0
        current.append(name)
        length += encoded
    if current:
        batches.append(current)
    return batches


def _types(
    names: List[str], credentials, request, post_id
) -> Tuple[Dict[str, Optional[str]], bool]:
    """Types by name, and whether every name got an answer."""
    found: Dict[str, Optional[str]] = {}
    complete = True
    for batch in _batches(names):
        try:
            result = request(
                SITE,
                INTERVAL,
                _api_url(
                    {
                        "page": "dapi",
                        "s": "tag",
                        "q": "index",
                        "json": "1",
                        "limit": str(TAG_BATCH),
                        "names": " ".join(batch),
                    },
                    credentials,
                ),
                headers={"Accept": "application/json"},
                max_bytes=API_MAX_BYTES,
                post_id=post_id,
                site_name=NAME,
            )
            answer = json.loads(result.content.decode("utf-8"))
        except (fetch.DownloadError, UnicodeError, ValueError):
            complete = False
            continue
        tags = answer.get("tag") if isinstance(answer, dict) else None
        if isinstance(tags, dict):
            tags = [tags]
        for tag in tags if isinstance(tags, list) else []:
            if isinstance(tag, dict) and isinstance(tag.get("name"), str):
                code = tag.get("type")
                found[tag["name"]] = TYPE_CODES.get(code)
        if any(name not in found for name in batch):
            complete = False
    return found, complete


def resolve(recognized: base.Recognized, request) -> base.ResolvedPost:
    post_id = recognized.post_id
    credentials = _credentials()
    if credentials is None:
        raise base.SiteNotConfiguredError(NAME)
    try:
        result = request(
            SITE,
            INTERVAL,
            _api_url(
                {
                    "page": "dapi",
                    "s": "post",
                    "q": "index",
                    "json": "1",
                    "id": str(post_id),
                },
                credentials,
            ),
            headers={"Accept": "application/json"},
            max_bytes=API_MAX_BYTES,
            post_id=post_id,
            site_name=NAME,
        )
    except fetch.DownloadHTTPError as ex:
        if ex.status in (401, 403):
            raise base.SiteRefusedError(NAME, post_id) from None
        if ex.status == 404:
            raise base.PostNotFoundError(
                NAME, post_id, visible=False
            ) from None
        raise base.SiteAnswerError(NAME, post_id) from None
    try:
        answer = json.loads(result.content.decode("utf-8"))
    except (UnicodeError, ValueError):
        raise base.SiteAnswerError(NAME, post_id) from None
    if not isinstance(answer, dict):
        raise base.SiteAnswerError(NAME, post_id)
    posts = answer.get("post")
    if isinstance(posts, dict):
        posts = [posts]
    if not posts:
        raise base.PostNotFoundError(NAME, post_id, visible=False)
    post = posts[0] if isinstance(posts, list) else None
    if not isinstance(post, dict) or post.get("id") != post_id:
        raise base.SiteAnswerError(NAME, post_id)
    file_url = post.get("file_url")
    if not isinstance(file_url, str) or not file_url:
        raise base.PostRestrictedError(NAME, post_id)
    names = (
        post.get("tags").split() if isinstance(post.get("tags"), str) else []
    )
    types, complete = _types(names, credentials, request, post_id)
    md5 = post.get("md5")
    return base.ResolvedPost(
        site=SITE,
        site_name=NAME,
        post_id=post_id,
        page_url=recognized.page_url,
        media_url=file_url,
        md5=md5 if isinstance(md5, str) and MD5.fullmatch(md5) else None,
        tags=[(name, types.get(name)) for name in names],
        types_complete=complete,
    )
