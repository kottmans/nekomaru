"""Site resolvers: post page URLs to original files through official APIs.

ARC-001 and ARCHITECTURE section 6a. A recognized post URL is resolved through
the site's API and its original file fetched; it never falls back to yt-dlp
or to a fetch of the page. Every API request goes through the guarded fetch
and the shared limiter.
"""

import hashlib
import urllib.parse
from typing import List, Optional

from szurubooru.func import fetch
from szurubooru.func.sources import (
    base,
    danbooru,
    konachan,
    limiter,
    yandere,
    zerochan,
)
from szurubooru.func.sources.base import (  # noqa: F401
    InvalidPostUrlError,
    Recognized,
    ResolvedPost,
    SourceError,
)

RESOLVERS = (danbooru, yandere, konachan, zerochan)

# Sites whose page links the server never fetches (REQ-036): their terms
# forbid automated retrieval. The companion extension imports from them while
# the user browses. Their media hosts are not listed, so a direct media link
# keeps the behaviour of any other (REQ-022).
EXTENSION_ONLY = {
    "gelbooru.com": "Gelbooru",
    "www.gelbooru.com": "Gelbooru",
    "pixiv.net": "Pixiv",
    "www.pixiv.net": "Pixiv",
}


def extension_only_site(host: str) -> Optional[str]:
    """The name of the extension-only site at a host, if any.

    A trailing root dot names the same DNS host, and case does not matter.
    The guarded fetch gives hosts in IDNA form, without port or user
    information.
    """
    return EXTENSION_ONLY.get(host.lower().rstrip("."))


def refuse_extension_only(target: fetch.Target) -> None:
    """Refuse a destination on an extension-only site's host.

    Every request of a link import passes this check before it is sent: the
    link itself, the URL yt-dlp prints, a site's API and media URLs, and each
    redirect target. yt-dlp's own requests pass the same check in its proxy.
    """
    site_name = extension_only_site(target.host)
    if site_name:
        raise base.ExtensionOnlySiteError(site_name)


def recognize(url: str) -> Optional[base.Recognized]:
    """The post a URL names, if a site recognizes it; None otherwise.

    The whole URL passes the fetch rules first. A malformed post URL on a
    site's post route raises InvalidPostUrlError rather than returning None.
    """
    target = fetch.parse_url(url)
    refuse_extension_only(target)
    parts = urllib.parse.urlsplit(url)
    for resolver in RESOLVERS:
        recognized = resolver.recognize(target, parts)
        if recognized:
            return recognized
    return None


def site_name_for_host(host: str) -> Optional[str]:
    """The name of the site a resolver serves at the host, if any."""
    for resolver in RESOLVERS:
        if host in resolver.HOSTS:
            if resolver is danbooru and host in danbooru.SAFE_HOSTS:
                return danbooru.SAFE_NAME
            return resolver.NAME
    return None


def page_url_for(url: str) -> Optional[str]:
    """The canonical page of a recognized post URL, without any request."""
    try:
        recognized = recognize(url)
    except fetch.DownloadError:
        return None
    return recognized.page_url if recognized else None


def _request(
    site: str,
    interval: float,
    url: str,
    *,
    post_id: int,
    site_name: str,
    **kwargs
) -> fetch.FetchResult:
    try:
        limiter.reserve(site, interval)
    except limiter.Busy:
        raise base.SiteBusyError(site_name) from None
    except limiter.CoolingDown as ex:
        raise base.SiteRateLimitedError(site_name, ex.seconds) from None
    try:
        return fetch.fetch(
            url,
            deadline_seconds=fetch.API_DEADLINE,
            follow_redirects=False,
            check_destination=refuse_extension_only,
            **kwargs
        )
    except fetch.DownloadHTTPError as ex:
        if ex.status in (429, 503):
            seconds = limiter.retry_after_seconds(ex.retry_after)
            limiter.cool_down(site, seconds)
            raise base.SiteRateLimitedError(site_name, seconds) from None
        raise
    except fetch.DownloadTimeoutError:
        raise base.SiteTimeoutError(site_name, post_id) from None
    except fetch.DownloadBusyError:
        raise base.SiteBusyError(site_name) from None
    except (fetch.DownloadTooLargeError, fetch.DownloadRefusedError):
        raise base.SiteAnswerError(site_name, post_id) from None
    except fetch.DownloadError as ex:
        if isinstance(ex, base.SourceError):
            raise
        raise base.SiteAnswerError(site_name, post_id) from None


def resolve(recognized: base.Recognized) -> base.ResolvedPost:
    for resolver in RESOLVERS:
        if resolver.SITE == recognized.site:
            return resolver.resolve(recognized, _request)
    raise base.InvalidPostUrlError(recognized.site_name)


def download(
    recognized: base.Recognized, chain: Optional[List[str]] = None
) -> bytes:
    """Resolve a recognized post and fetch its original file.

    ``chain``, when given, receives the media URL and its redirect targets.
    """
    resolved = resolve(recognized)
    if chain is not None:
        chain.append(resolved.media_url)
    try:
        content = fetch.fetch(
            resolved.media_url,
            referer=resolved.page_url,
            check_destination=refuse_extension_only,
        )
    except (fetch.DownloadTooLargeError, base.ExtensionOnlySiteError):
        raise
    except fetch.DownloadError:
        raise base.MediaDownloadError(
            resolved.site_name, resolved.post_id
        ) from None
    if chain is not None:
        chain.extend(content.chain)
    if resolved.md5 and hashlib.md5(content.content).hexdigest() != (
        resolved.md5
    ):
        raise base.ChecksumMismatchError(resolved.site_name, resolved.post_id)
    return content.content


def usable_sites() -> List[str]:
    """Sites usable with the current configuration."""
    return [
        resolver.SITE
        for resolver in RESOLVERS
        if getattr(resolver, "configured", lambda: True)()
    ]
