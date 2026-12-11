"""Types and errors shared by the site resolvers (ARC-001)."""

import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from szurubooru.func import fetch

# A post ID: ASCII digits without a leading zero, 1 to 12 of them.
POST_ID = re.compile(r"[1-9][0-9]{0,11}")


@dataclass
class Recognized:
    """A post page URL a site resolver recognized; nothing fetched yet."""

    site: str
    site_name: str
    origin: str
    post_id: int
    page_url: str


@dataclass
class ResolvedPost:
    site: str
    site_name: str
    post_id: int
    page_url: str
    media_url: str
    md5: Optional[str]
    tags: List[Tuple[str, Optional[str]]] = field(default_factory=list)
    # False when some tag types could not be had (a failed type lookup).
    types_complete: bool = True


class SourceError(fetch.DownloadError):
    pass


def _post(site_name: str, post_id: Optional[int]) -> str:
    return (
        "%s post %d" % (site_name, post_id)
        if post_id is not None
        else "the %s post" % site_name
    )


class InvalidPostUrlError(SourceError):
    def __init__(self, site_name: str) -> None:
        super().__init__("That is not a valid %s post URL." % site_name)


class PostNotFoundError(SourceError):
    def __init__(self, site_name: str, post_id: int, visible=True) -> None:
        super().__init__(
            "%s was not found." % _post(site_name, post_id)
            if visible
            else "%s was not found or is not visible to this instance."
            % _post(site_name, post_id)
        )


class PostDeletedError(SourceError):
    def __init__(self, site_name: str, post_id: int) -> None:
        super().__init__("%s was deleted." % _post(site_name, post_id))


class PostRestrictedError(SourceError):
    def __init__(self, site_name: str, post_id: int) -> None:
        super().__init__(
            "%s does not offer the original file of %s to this instance."
            % (
                site_name,
                _post(site_name, post_id).replace(site_name + " ", ""),
            )
        )


class PostNotShownError(SourceError):
    def __init__(self, site_name: str, post_id: int, shown: str) -> None:
        super().__init__(
            "%s does not show post %d; it shows %s."
            % (site_name, post_id, shown)
        )


class ExtensionOnlySiteError(SourceError):
    def __init__(self, site_name: str) -> None:
        super().__init__(
            "This instance does not import %s page links, because %s's terms "
            "forbid automated retrieval. Import the post with the Nekomaru "
            "Importer browser extension while viewing its page, or upload the "
            "file." % (site_name, site_name)
        )


class SiteRefusedError(SourceError):
    def __init__(self, site_name: str, post_id: int) -> None:
        super().__init__(
            "%s refused the request for %s; its credentials may be missing "
            "or wrong." % (site_name, _post(site_name, post_id))
        )


class SiteNotConfiguredError(SourceError):
    def __init__(self, site_name: str) -> None:
        super().__init__(
            "Importing from %s needs settings this instance does not have."
            % site_name
        )


class SiteRateLimitedError(SourceError):
    def __init__(self, site_name: str, seconds: float) -> None:
        super().__init__(
            "%s is limiting requests; try again in %d s."
            % (site_name, max(1, round(seconds)))
        )


class SiteBusyError(SourceError):
    def __init__(self, site_name: str) -> None:
        super().__init__(
            "Too many requests to %s are waiting; try again shortly."
            % site_name
        )


class SiteTimeoutError(SourceError):
    def __init__(self, site_name: str, post_id: int) -> None:
        super().__init__(
            "%s did not answer in time for %s."
            % (site_name, _post(site_name, post_id))
        )


class SiteAnswerError(SourceError):
    def __init__(self, site_name: str, post_id: int) -> None:
        super().__init__(
            "%s's answer for %s could not be understood."
            % (site_name, _post(site_name, post_id))
        )


class MediaDownloadError(SourceError):
    def __init__(self, site_name: str, post_id: int) -> None:
        super().__init__(
            "The file of %s could not be downloaded."
            % _post(site_name, post_id)
        )


class ChecksumMismatchError(SourceError):
    def __init__(self, site_name: str, post_id: int) -> None:
        super().__init__(
            "The file downloaded for %s does not match %s's checksum."
            % (_post(site_name, post_id), site_name)
        )
