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

_PAGE_TYPES = ("text/html", "application/xhtml+xml")
_PAGE_STARTS = (b"<!doctype html", b"<html")


class UnsupportedPageError(fetch.DownloadError):
    """A link that gave a web page, not media, and that no site resolves."""

    def __init__(self, host: str, site_name: Optional[str]) -> None:
        if site_name:
            first = (
                "This %s link is not a post page the instance can import."
                % (site_name)
            )
        else:
            first = "Page links from %s cannot be imported." % host
        super().__init__(
            first
            + " Paste the link of the image itself, upload the file, or use "
            "the Nekomaru Importer browser extension while viewing the page."
        )


def _is_page(result: fetch.FetchResult) -> bool:
    if mime.get_mime_type(result.content) != "application/octet-stream":
        return False
    content_type = (result.content_type or "").split(";")[0].strip().lower()
    start = result.content[:512].lstrip().lower()
    return content_type in _PAGE_TYPES or start.startswith(_PAGE_STARTS)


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
    failure is reported, except that a web page yt-dlp could not extract from
    is reported as an unsupported page link.

    A link that gives a web page rather than media is refused with a message
    that names the alternatives (T-033).
    """
    assert url
    if chain is not None:
        chain.append(url)
    if resolve_posts:
        recognized = sources.recognize(url)
        if recognized:
            return sources.download(recognized, chain)

    # A link import (T-033) never sends a request to an extension-only site,
    # wherever yt-dlp or a redirect leads. Thumbnails and avatars keep the
    # fetch rules of any other download.
    check_destination = (
        sources.refuse_extension_only if resolve_posts else None
    )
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

    result = fetch.fetch(target, check_destination=check_destination)
    if chain is not None:
        chain.extend(result.chain)
    content = result.content

    if _is_page(result) and not isinstance(
        downloader_error, video_downloader.Unavailable
    ):
        host = fetch.parse_url(url).host
        raise UnsupportedPageError(host, sources.site_name_for_host(host))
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
