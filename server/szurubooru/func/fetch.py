"""The guarded fetch: every outbound download goes through here (SEC-001).

For every request and every redirect it accepts only http and https URLs
without user information, resolves the host and refuses unless every address
is public, connects to the address it checked while keeping the host name for
TLS and the Host header, follows at most five redirects itself, ignores proxy
settings, and
limits time and size. Errors name only the destination host, never a URL.
"""

import http.client
import io
import ipaddress
import socket
import ssl
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Union

from szurubooru import config, errors

Address = Union[ipaddress.IPv4Address, ipaddress.IPv6Address]

MEDIA_DEADLINE = 120.0
API_DEADLINE = 15.0
CONNECT_TIMEOUT = 10.0
READ_GAP = 30.0
MAX_REDIRECTS = 5
DNS_POOL_SIZE = 4
CHUNK_SIZE = 2**15
DEFAULT_USER_AGENT = "Nekomaru (szurubooru fork)"
REDIRECT_STATUSES = (301, 302, 303, 307, 308)

_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_SIX_TO_FOUR = ipaddress.ip_network("2002::/16")
_ALWAYS_REFUSED = [
    ipaddress.ip_network("2001::/32"),  # Teredo
    ipaddress.ip_network("64:ff9b:1::/48"),  # NAT64 local use
    # Site-local: deprecated (RFC 3879) and so counted as global by the
    # standard library, but a network may still route it internally.
    ipaddress.ip_network("fec0::/10"),
]


class DownloadError(errors.ProcessingError):
    pass


class DownloadTooLargeError(DownloadError):
    pass


class DownloadRefusedError(DownloadError):
    pass


class DownloadTimeoutError(DownloadError):
    pass


class DownloadBusyError(DownloadError):
    pass


class DownloadHTTPError(DownloadError):
    """A response with an unsuccessful status, which callers can inspect.

    The message holds the numeric status only: the status line's reason
    phrase is the remote server's free text and may repeat request data.
    """

    def __init__(self, status: int, retry_after: Optional[str]):
        super().__init__("Download target returned HTTP %d." % status)
        self.status = status
        self.retry_after = retry_after


@dataclass
class Target:
    scheme: str
    host: str
    port: int
    path: str

    @property
    def origin(self) -> str:
        default = 443 if self.scheme == "https" else 80
        host = "[%s]" % self.host if ":" in self.host else self.host
        port = "" if self.port == default else ":%d" % self.port
        return "%s://%s%s" % (self.scheme, host, port)

    @property
    def url(self) -> str:
        return self.origin + self.path


@dataclass
class FetchResult:
    content: bytes
    final_url: str
    chain: List[str] = field(default_factory=list)
    content_type: Optional[str] = None


def parse_url(url: str) -> Target:
    """Parse and check a URL under the fetch rules, or refuse it."""
    if not isinstance(url, str) or not url or len(url) > 8192:
        raise DownloadRefusedError("The URL is not valid.")
    if any(ord(char) < 33 or ord(char) == 127 for char in url):
        raise DownloadRefusedError("The URL is not valid.")
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError:
        raise DownloadRefusedError("The URL is not valid.") from None
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise DownloadRefusedError("Only http and https URLs can be fetched.")
    if "@" in parts.netloc:
        raise DownloadRefusedError("URLs with credentials are refused.")
    host = parts.hostname
    if not host:
        raise DownloadRefusedError("The URL has no host.")
    try:
        host = host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise DownloadRefusedError("The URL's host is not valid.") from None
    if port is None:
        port = 443 if scheme == "https" else 80
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    return Target(scheme, host, port, path)


def comparable_url(url: str) -> Optional[str]:
    """A URL's form for "is this the same URL" (SEC-001's source rules).

    Scheme and host lowercased, the host in IDNA form, the scheme's default
    port removed, path and query kept, user information and fragment
    dropped. None for text that is not an http or https URL.
    """
    try:
        parts = urllib.parse.urlsplit(url.strip())
        port = parts.port
        host = parts.hostname
    except (ValueError, AttributeError):
        return None
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https") or not host:
        return None
    try:
        host = host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        return None
    if ":" in host:
        host = "[%s]" % host
    if port is not None and port != (443 if scheme == "https" else 80):
        host += ":%d" % port
    query = "?" + parts.query if parts.query else ""
    return "%s://%s%s%s" % (scheme, host, parts.path or "/", query)


def _embedded_ipv4(address: ipaddress.IPv6Address) -> Optional[Address]:
    if address.ipv4_mapped:
        return address.ipv4_mapped
    if address in _NAT64:
        return ipaddress.IPv4Address(int(address) & 0xFFFFFFFF)
    if address in _SIX_TO_FOUR:
        return ipaddress.IPv4Address((int(address) >> 80) & 0xFFFFFFFF)
    return None


def _refused_networks() -> List[ipaddress._BaseNetwork]:
    settings = (config.config or {}).get("url_import") or {}
    networks = []
    for entry in settings.get("refused_networks") or []:
        networks.append(ipaddress.ip_network(str(entry), strict=False))
    return networks


def _refused_by_deployment(address: Address) -> bool:
    return any(
        address.version == network.version and address in network
        for network in _refused_networks()
    )


def is_public_address(address: Address) -> bool:
    """Whether an address may be connected to (SEC-001 rule 2).

    A deployment's refused networks apply to the address itself, which is
    what the connector dials, and also to any IPv4 address it embeds.
    """
    if _refused_by_deployment(address):
        return False
    if isinstance(address, ipaddress.IPv6Address):
        if address.scope_id:
            return False
        if any(address in network for network in _ALWAYS_REFUSED):
            return False
        embedded = _embedded_ipv4(address)
        if embedded is not None:
            return is_public_address(embedded)
    if (
        not address.is_global
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
        or address.is_loopback
        or address.is_link_local
        or address.is_private
    ):
        return False
    return True


def _system_resolve(host: str, port: int) -> List[Address]:
    addresses = []
    for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
        sockaddr = info[4]
        text = sockaddr[0]
        if len(sockaddr) >= 4 and sockaddr[3]:
            text = "%s%%%d" % (text, sockaddr[3])
        address = ipaddress.ip_address(text)
        if address not in addresses:
            addresses.append(address)
    return addresses


def _system_connect(
    address: Address, port: int, timeout: float
) -> socket.socket:
    return socket.create_connection((str(address), port), timeout=timeout)


def _tls_context() -> ssl.SSLContext:
    return ssl.create_default_context()


# Seams for tests: the resolver, the connector and the TLS context.
resolver: Callable[[str, int], List[Address]] = _system_resolve
connector: Callable[[Address, int, float], socket.socket] = _system_connect
tls_context: Callable[[], ssl.SSLContext] = _tls_context

_dns_pool = ThreadPoolExecutor(
    max_workers=DNS_POOL_SIZE, thread_name_prefix="fetch-dns"
)
_dns_slots = threading.BoundedSemaphore(DNS_POOL_SIZE)


def _remaining(deadline: float) -> float:
    left = deadline - time.monotonic()
    if left <= 0:
        raise DownloadTimeoutError("The download took too long.")
    return left


def resolve(host: str, port: int, deadline: float) -> List[Address]:
    """The host's addresses, all of them public, within the deadline."""
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        addresses = [literal]
    else:
        if not _dns_slots.acquire(blocking=False):
            raise DownloadBusyError("Too many downloads are starting at once.")
        future = _dns_pool.submit(resolver, host, port)
        future.add_done_callback(lambda _future: _dns_slots.release())
        try:
            addresses = future.result(timeout=_remaining(deadline))
        except FutureTimeoutError:
            raise DownloadTimeoutError(
                "Looking up %s took too long." % host
            ) from None
        except (OSError, UnicodeError, ValueError):
            raise DownloadError("Could not find the host %s." % host) from None
    if not addresses:
        raise DownloadError("Could not find the host %s." % host)
    if not all(is_public_address(address) for address in addresses):
        raise DownloadRefusedError("Downloads from %s are not allowed." % host)
    return addresses


class _DeadlineReader(io.RawIOBase):
    """A socket's input that sets the time left before every receive.

    http.client reads a response head in many small reads, each of which a
    plain socket timeout bounds on its own; reading through this bounds them
    all, and the body, by the download's deadline.
    """

    def __init__(self, sock: socket.socket, deadline: float) -> None:
        super().__init__()
        self._sock = sock
        self._deadline = deadline

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        self._sock.settimeout(min(READ_GAP, _remaining(self._deadline)))
        return self._sock.recv_into(buffer)


class _DeadlineSocket:
    """What http.client.HTTPResponse uses of a socket: its input file."""

    def __init__(self, sock: socket.socket, deadline: float) -> None:
        self._sock = sock
        self._deadline = deadline

    def makefile(self, *_args, **_kwargs) -> io.BufferedReader:
        return io.BufferedReader(_DeadlineReader(self._sock, self._deadline))


class _PinnedConnection(http.client.HTTPConnection):
    """An HTTP connection over a socket that is already connected."""

    def __init__(
        self, target: Target, sock: socket.socket, deadline: float
    ) -> None:
        super().__init__(target.host, target.port)
        # The Host header names a port only when it is not the scheme's
        # default; some servers refuse "host:443" on https.
        self.default_port = 443 if target.scheme == "https" else 80
        self.sock = sock
        reader = _DeadlineSocket(sock, deadline)
        self.response_class = (
            lambda _sock, *args, **kwargs: http.client.HTTPResponse(
                reader, *args, **kwargs
            )
        )

    def connect(self) -> None:
        pass

    def close(self) -> None:
        # http.client closes the socket as soon as a response says it will
        # close; the fetch still reads the body through it and closes it.
        pass


def _open(target: Target, deadline: float) -> socket.socket:
    addresses = resolve(target.host, target.port, deadline)
    sock = None
    last_error: Optional[Exception] = None
    for address in addresses:
        try:
            timeout = min(CONNECT_TIMEOUT, _remaining(deadline))
            sock = connector(address, target.port, timeout)
            break
        except DownloadTimeoutError:
            raise
        except (OSError, socket.timeout) as ex:
            last_error = ex
    if sock is None:
        if isinstance(last_error, socket.timeout):
            raise DownloadTimeoutError(
                "Connecting to %s took too long." % target.host
            )
        raise DownloadError("Could not connect to %s." % target.host)
    try:
        sock.settimeout(min(READ_GAP, _remaining(deadline)))
        if target.scheme == "https":
            sock = tls_context().wrap_socket(sock, server_hostname=target.host)
    except ssl.SSLError:
        sock.close()
        raise DownloadError(
            "The secure connection to %s failed." % target.host
        ) from None
    except (OSError, socket.timeout):
        sock.close()
        raise DownloadTimeoutError(
            "Connecting to %s took too long." % target.host
        ) from None
    return sock


def _read_body(
    response: http.client.HTTPResponse,
    target: Target,
    max_bytes: int,
    deadline: float,
) -> bytes:
    length = response.getheader("Content-Length")
    if length and length.isdigit() and int(length) > max_bytes:
        raise DownloadTooLargeError(
            "Download target exceeds maximum. (%d)" % max_bytes
        )
    chunks = []
    total = 0
    while True:
        try:
            # read1 returns what has arrived; every receive under it is
            # bounded by the deadline (_DeadlineReader).
            chunk = response.read1(CHUNK_SIZE)
        except (socket.timeout, TimeoutError):
            raise DownloadTimeoutError(
                "%s stopped sending data." % target.host
            ) from None
        except (OSError, http.client.HTTPException):
            raise DownloadError(
                "The download from %s was interrupted." % target.host
            ) from None
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise DownloadTooLargeError(
                "Download target exceeds maximum. (%d)" % max_bytes
            )
        chunks.append(chunk)
        _remaining(deadline)
    return b"".join(chunks)


def _user_agent() -> str:
    configured = (config.config or {}).get("user_agent")
    return configured or DEFAULT_USER_AGENT


def fetch(
    url: str,
    *,
    deadline_seconds: float = MEDIA_DEADLINE,
    max_bytes: Optional[int] = None,
    referer: Optional[str] = None,
    follow_redirects: bool = True,
    headers: Optional[Dict[str, str]] = None,
    credential_headers: Optional[Dict[str, str]] = None,
    credential_origin: Optional[str] = None,
    user_agent: Optional[str] = None,
    check_destination: Optional[Callable[[Target], None]] = None,
) -> FetchResult:
    """Fetch a URL under the rules of SEC-001.

    ``referer`` defaults to the origin of the URL. ``credential_headers`` are
    sent only on a request to ``credential_origin`` over https.
    ``check_destination``, when given, sees the URL and every redirect target
    before it is requested, and raises to refuse it.
    """
    deadline = time.monotonic() + deadline_seconds
    if max_bytes is None:
        max_bytes = int((config.config or {}).get("max_dl_filesize") or 25e6)
    target = parse_url(url)
    chain: List[str] = []
    for _hop in range(MAX_REDIRECTS + 1):
        if check_destination is not None:
            check_destination(target)
        chain.append(target.url)
        request_headers = {
            "User-Agent": user_agent or _user_agent(),
            "Referer": referer or target.origin + "/",
            "Accept": "*/*",
            "Accept-Encoding": "identity",
            "Connection": "close",
        }
        request_headers.update(headers or {})
        if (
            credential_headers
            and target.scheme == "https"
            and target.origin == credential_origin
        ):
            request_headers.update(credential_headers)
        sock = _open(target, deadline)
        connection = _PinnedConnection(target, sock, deadline)
        response = None
        try:
            try:
                connection.request("GET", target.path, headers=request_headers)
                response = connection.getresponse()
            except (socket.timeout, TimeoutError):
                raise DownloadTimeoutError(
                    "%s did not answer in time." % target.host
                ) from None
            except (OSError, http.client.HTTPException):
                raise DownloadError(
                    "%s did not answer properly." % target.host
                ) from None
            location = response.getheader("Location")
            if response.status in REDIRECT_STATUSES and location:
                if not follow_redirects:
                    raise DownloadError(
                        "%s answered with an unexpected redirect."
                        % target.host
                    )
                target = parse_url(urllib.parse.urljoin(target.url, location))
                continue
            if not 200 <= response.status < 300:
                raise DownloadHTTPError(
                    response.status, response.getheader("Retry-After")
                )
            content = _read_body(response, target, max_bytes, deadline)
            return FetchResult(
                content=content,
                final_url=target.url,
                chain=chain,
                content_type=response.getheader("Content-Type"),
            )
        finally:
            if response is not None:
                response.close()
            sock.close()
    raise DownloadRefusedError("The download was redirected too many times.")
