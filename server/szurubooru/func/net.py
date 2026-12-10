import json
import logging
import urllib.error
import urllib.request
from threading import Thread
from typing import Any, Dict, List, Optional

from szurubooru import config
from szurubooru.func import fetch, mime, sources, video_downloader

logger = logging.getLogger(__name__)

# The download errors live with the guarded fetch; the names stay here.
DownloadError = fetch.DownloadError
DownloadTooLargeError = fetch.DownloadTooLargeError


def download(
    url: str,
    use_video_downloader: bool = False,
    resolve_posts: bool = True,
    chain: Optional[List[str]] = None,
) -> bytes:
    """Download a URL through the guarded fetch (SEC-001).

    A post page URL a site recognizes is resolved through the site's API and
    its original file fetched (ARC-001), never handed to yt-dlp or fetched as
    a page. ``resolve_posts`` is false for thumbnails and avatars.

    ``chain``, when given, receives every URL requested to obtain the content:
    the submitted URL, a site's media URL, the URL yt-dlp printed, and each
    redirect target (SEC-001's source rules).

    With the downloader privilege, yt-dlp runs first, in its sandbox, and the
    URL it prints is fetched instead. If yt-dlp fails or is unavailable, the
    URL itself is fetched; when that gives no recognized media, the yt-dlp
    failure is reported.
    """
    assert url
    if chain is not None:
        chain.append(url)
    if resolve_posts:
        recognized = sources.recognize(url)
        if recognized:
            return sources.download(recognized, chain)

    downloader_error = None
    target = url
    if use_video_downloader:
        try:
            target = video_downloader.extract_url(url) or url
        except (
            video_downloader.ExtractionError,
            video_downloader.Unavailable,
        ) as ex:
            downloader_error = ex

    result = fetch.fetch(target)
    if chain is not None:
        chain.extend(result.chain)
    content = result.content

    if (
        downloader_error
        and mime.get_mime_type(content) == "application/octet-stream"
    ):
        raise downloader_error

    return content


def post_to_webhooks(payload: Dict[str, Any]) -> List[Thread]:
    threads = [
        Thread(target=_post_to_webhook, args=(webhook, payload), daemon=False)
        for webhook in (config.config["webhooks"] or [])
    ]
    for thread in threads:
        thread.start()
    return threads


def _post_to_webhook(webhook: str, payload: Dict[str, Any]) -> int:
    req = urllib.request.Request(webhook)
    req.data = json.dumps(
        payload,
        default=lambda x: x.isoformat("T") + "Z",
    ).encode("utf-8")
    req.add_header("Content-Type", "application/json")
    try:
        res = urllib.request.urlopen(req)
        if not 200 <= res.status <= 299:
            logger.warning(
                f"Webhook {webhook} returned {res.status} {res.reason}"
            )
        return res.status
    except urllib.error.URLError as ex:
        logger.warning(f"Unable to call webhook {webhook}: {ex}")
        return 400
