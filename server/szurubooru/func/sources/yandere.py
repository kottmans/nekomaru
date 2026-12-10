"""yande.re post pages, resolved through its Moebooru JSON API (T-014).

Requests carry filter=1, Moebooru's API switch for its own visibility check
(can_be_seen_by), so a post withheld from this instance is left out of the
answer instead of returned (T-019). An empty answer is therefore "not found or
not visible": anonymous requests do not tell the two apart.
"""

import json
import re
import urllib.parse
from typing import List, Optional, Tuple

from szurubooru.func import fetch
from szurubooru.func.sources import base

SITE = "yandere"
NAME = "yande.re"
HOSTS = ("yande.re",)
ORIGIN = "https://yande.re"
INTERVAL = 1.0
API_MAX_BYTES = 2 * 1024 * 1024
MD5 = re.compile(r"[0-9a-f]{32}")


def recognize(
    target: fetch.Target, parts: urllib.parse.SplitResult
) -> Optional[base.Recognized]:
    if target.host not in HOSTS or parts.port is not None:
        return None
    path = parts.path
    if not path.startswith("/post/show/"):
        return None
    segments = path[len("/post/show/") :].split("/")
    post_id = segments[0]
    # The ID may be followed by "/" and one title segment, nothing more.
    if len(segments) > 2 or not base.POST_ID.fullmatch(post_id):
        raise base.InvalidPostUrlError(NAME)
    return base.Recognized(
        site=SITE,
        site_name=NAME,
        origin=ORIGIN,
        post_id=int(post_id),
        page_url="%s/post/show/%s" % (ORIGIN, post_id),
    )


def _tags(post: dict, types: object) -> List[Tuple[str, Optional[str]]]:
    names = post.get("tags")
    if not isinstance(names, str):
        return []
    known = types if isinstance(types, dict) else {}
    result = []
    for name in names.split():
        tag_type = known.get(name)
        result.append((name, tag_type if isinstance(tag_type, str) else None))
    return result


def resolve(recognized: base.Recognized, request) -> base.ResolvedPost:
    post_id = recognized.post_id
    url = "%s/post.json?tags=id:%d&api_version=2&include_tags=1&filter=1" % (
        ORIGIN,
        post_id,
    )
    try:
        result = request(
            SITE,
            INTERVAL,
            url,
            headers={"Accept": "application/json"},
            max_bytes=API_MAX_BYTES,
            post_id=post_id,
            site_name=NAME,
        )
    except fetch.DownloadHTTPError as ex:
        if ex.status == 404:
            raise base.PostNotFoundError(
                NAME, post_id, visible=False
            ) from None
        if ex.status in (401, 403):
            raise base.SiteRefusedError(NAME, post_id) from None
        raise base.SiteAnswerError(NAME, post_id) from None
    try:
        answer = json.loads(result.content.decode("utf-8"))
    except (UnicodeError, ValueError):
        raise base.SiteAnswerError(NAME, post_id) from None
    if not isinstance(answer, dict) or not isinstance(
        answer.get("posts"), list
    ):
        raise base.SiteAnswerError(NAME, post_id)
    if not answer["posts"]:
        raise base.PostNotFoundError(NAME, post_id, visible=False)
    post = answer["posts"][0]
    if not isinstance(post, dict) or post.get("id") != post_id:
        raise base.SiteAnswerError(NAME, post_id)
    if post.get("status") == "deleted":
        raise base.PostDeletedError(NAME, post_id)
    file_url = post.get("file_url")
    if not isinstance(file_url, str) or not file_url:
        raise base.PostRestrictedError(NAME, post_id)
    md5 = post.get("md5")
    return base.ResolvedPost(
        site=SITE,
        site_name=NAME,
        post_id=post_id,
        page_url=recognized.page_url,
        media_url=file_url,
        md5=md5 if isinstance(md5, str) and MD5.fullmatch(md5) else None,
        tags=_tags(post, answer.get("tags")),
    )
