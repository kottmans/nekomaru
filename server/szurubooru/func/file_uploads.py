"""Staged uploads, each with its own token and provenance record (SEC-001).

Every staging request gets a new random token, its own content file and its
own record of how the content arrived: as uploaded bytes, or by fetch, with an
HMAC of each URL of the fetch chain under a random key kept in the record (so a
server secret rotation cannot break matching) and the canonical page of a
resolved post. The record holds no URL. A token is published only once both
parts are written; a token whose content or record is missing, unreadable or
inconsistent, including any token from before this scheme, is unavailable.
Both parts are purged together after MAX_MINUTES.
"""

import hashlib
import hmac
import json
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from szurubooru.func import fetch, files

MAX_MINUTES = 60
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
_HEX = re.compile(r"[0-9a-f]{64}")
_KINDS = ("bytes", "fetch")


@dataclass
class Provenance:
    kind: str
    key: str = ""
    hmacs: List[str] = field(default_factory=list)
    page_url: Optional[str] = None

    def matches(self, url: str) -> bool:
        """Whether a URL is the same as one the content was fetched through."""
        comparable = fetch.comparable_url(url)
        if not comparable or not self.key:
            return False
        digest = _digest(self.key, comparable)
        return any(hmac.compare_digest(digest, known) for known in self.hmacs)


def _digest(key: str, comparable: str) -> str:
    return hmac.new(
        bytes.fromhex(key), comparable.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def provenance_for(
    fetch_chain: Optional[List[str]], page_url: Optional[str] = None
) -> Provenance:
    """A record for uploaded bytes (no chain) or for fetched content."""
    if not fetch_chain:
        return Provenance(kind="bytes")
    key = secrets.token_hex(32)
    hmacs = []
    for url in fetch_chain:
        comparable = fetch.comparable_url(url)
        if comparable:
            digest = _digest(key, comparable)
            if digest not in hmacs:
                hmacs.append(digest)
    return Provenance(kind="fetch", key=key, hmacs=hmacs, page_url=page_url)


def _content_path(token: str) -> str:
    return "temporary-uploads/%s.dat" % token


def _record_path(token: str) -> str:
    return "temporary-uploads/%s.json" % token


def purge_old_uploads() -> None:
    now = datetime.now()
    for file in files.scan("temporary-uploads"):
        file_time = datetime.fromtimestamp(file.stat().st_ctime)
        if now - file_time > timedelta(minutes=MAX_MINUTES):
            files.delete("temporary-uploads/%s" % file.name)


def _read_record(raw: bytes) -> Optional[Provenance]:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("kind") not in _KINDS:
        return None
    if data["kind"] == "bytes":
        return Provenance(kind="bytes")
    key, hmacs, page_url = data.get("key"), data.get("hmacs"), data.get("page")
    if (
        not isinstance(key, str)
        or not _HEX.fullmatch(key)
        or not isinstance(hmacs, list)
        or not all(isinstance(x, str) and _HEX.fullmatch(x) for x in hmacs)
        or not (page_url is None or isinstance(page_url, str))
    ):
        return None
    return Provenance(kind="fetch", key=key, hmacs=hmacs, page_url=page_url)


def get(token: str) -> Optional[Tuple[bytes, Provenance]]:
    """The staged content and its record, or None if either is unavailable."""
    if not isinstance(token, str) or not TOKEN.fullmatch(token):
        return None
    content = files.get(_content_path(token))
    raw = files.get(_record_path(token))
    if content is None or raw is None:
        return None
    provenance = _read_record(raw)
    if provenance is None:
        return None
    return content, provenance


def save(content: bytes, provenance: Provenance) -> str:
    """Stage content under a new token, published once both parts exist."""
    token = secrets.token_urlsafe(32)
    record = {"kind": provenance.kind}
    if provenance.kind == "fetch":
        record.update(
            {
                "key": provenance.key,
                "hmacs": provenance.hmacs,
                "page": provenance.page_url,
            }
        )
    try:
        files.save(_content_path(token), content)
        files.save(_record_path(token), json.dumps(record).encode("utf-8"))
    except OSError:
        files.delete(_content_path(token))
        files.delete(_record_path(token))
        raise
    return token
