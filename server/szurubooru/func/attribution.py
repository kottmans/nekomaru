"""Post sources never repeat a URL the content was fetched from (SEC-001).

A source is a list of entries, one per line. Each entry that is the same URL
(``fetch.comparable_url``) as any URL the content was fetched through, redirect
targets included, is removed: those URLs can carry credentials in their path
or query. For a staged upload the comparison uses the HMACs of its record. The
server never adds an entry of its own except a resolved post's canonical page.
"""

from typing import Iterable, List, Optional

from szurubooru.func import fetch
from szurubooru.func.file_uploads import Provenance


def entries(source: str) -> List[str]:
    return [
        line.strip() for line in (source or "").splitlines() if line.strip()
    ]


def is_fetch_url(
    entry: str,
    fetch_chain: Iterable[str],
    provenance: Optional[Provenance],
) -> bool:
    comparable = fetch.comparable_url(entry)
    if comparable is None:
        return False
    if any(fetch.comparable_url(url) == comparable for url in fetch_chain):
        return True
    return provenance is not None and provenance.matches(entry)


def filtered(
    source: str,
    fetch_chain: Iterable[str],
    provenance: Optional[Provenance],
) -> str:
    chain = list(fetch_chain)
    kept = [
        entry
        for entry in entries(source)
        if not is_fetch_url(entry, chain, provenance)
    ]
    return "\n".join(kept)


def for_new_post(
    source_given: bool,
    source: str,
    fetch_chain: Iterable[str],
    provenance: Optional[Provenance],
    canonical_page: Optional[str],
) -> str:
    """A new post's source: the client's entries less fetch URLs, else the
    canonical page of a resolved post, else none."""
    result = filtered(source, fetch_chain, provenance) if source_given else ""
    return result or canonical_page or ""
