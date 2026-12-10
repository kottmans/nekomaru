"""A small fake web for download tests, served on the loopback interface.

The guarded fetch refuses loopback addresses, so tests give it a resolver that
answers a public address (example.com's, never contacted) for the test host
names and a connector that reaches the fixture servers instead. The address
check therefore runs exactly as in production; only name resolution and the
socket's peer are substituted.
"""

import http.server
import ipaddress
import os
import socket
import ssl
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

PUBLIC_ADDRESS = ipaddress.ip_address("93.184.215.14")
TLS_DIR = os.path.join(os.path.dirname(__file__), "assets", "tls")
BOORU_HOSTS = (
    "danbooru.donmai.us",
    "safebooru.donmai.us",
    "cdn.donmai.us",
    "yande.re",
    "files.yande.re",
    "gelbooru.com",
    "img3.gelbooru.com",
    "www.zerochan.net",
    "static.zerochan.net",
)


@dataclass
class Route:
    status: int = 200
    headers: Dict[str, str] = field(default_factory=dict)
    body: bytes = b""
    delay_before_headers: float = 0.0
    chunk_delay: Optional[float] = None
    chunks: int = 1
    send_length: bool = True
    header_delay: Optional[float] = None
    reason: Optional[str] = None


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        web = self.server.web
        web.requests.append(
            {
                "server": self.server.name,
                "path": self.path,
                "headers": dict(self.headers.items()),
            }
        )
        route = web.routes.get(self.path, Route(status=404, body=b"missing"))
        if route.delay_before_headers:
            time.sleep(route.delay_before_headers)
        if route.header_delay is not None:
            # A head that never ends: one header line every header_delay.
            self.wfile.write(b"HTTP/1.1 200 OK\r\n")
            for number in range(route.chunks):
                self.wfile.write(b"X-Pad-%d: x\r\n" % number)
                self.wfile.flush()
                time.sleep(route.header_delay)
            return
        self.send_response(route.status, route.reason)
        for name, value in route.headers.items():
            self.send_header(name, value)
        if route.chunk_delay is None:
            if route.send_length:
                self.send_header("Content-Length", str(len(route.body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(route.body)
            return
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Connection", "close")
        self.end_headers()
        for _ in range(route.chunks):
            self.wfile.write(b"%x\r\n%s\r\n" % (len(route.body), route.body))
            self.wfile.flush()
            time.sleep(route.chunk_delay)
        self.wfile.write(b"0\r\n\r\n")

    def log_message(self, *_args) -> None:
        pass

    def handle(self) -> None:
        try:
            super().handle()
        except (ConnectionError, ssl.SSLError, OSError):
            pass


class _Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class FakeWeb:
    """Plain HTTP on one port, TLS for media.test and other.test on others."""

    def __init__(self) -> None:
        self.routes: Dict[str, Route] = {}
        self.requests: List[dict] = []
        self.connections: List[Tuple[str, int]] = []
        self.names: Dict[str, List[ipaddress._BaseAddress]] = {
            "media.test": [PUBLIC_ADDRESS],
            "other.test": [PUBLIC_ADDRESS],
            "cdn.test": [PUBLIC_ADDRESS],
        }
        for host in BOORU_HOSTS:
            self.names[host] = [PUBLIC_ADDRESS]
        self._servers: List[_Server] = []
        self.http_port = self._start("http", None)
        self.tls_port = self._start("tls-media", "media.test")
        self.wrong_tls_port = self._start("tls-other", "other.test")
        # Port 443 reaches a server presenting the booru hosts' certificate,
        # so site API and media requests use their real URLs.
        self.booru_port = self._start("tls-boorus", "boorus")
        self.port_map = {443: self.booru_port}

    def _start(self, name: str, cert_name: Optional[str]) -> int:
        server = _Server(("127.0.0.1", 0), _Handler)
        server.web = self
        server.name = name
        if cert_name:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(
                os.path.join(TLS_DIR, cert_name + ".pem"),
                os.path.join(TLS_DIR, cert_name + ".key"),
            )
            server.socket = context.wrap_socket(
                server.socket, server_side=True
            )
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self._servers.append(server)
        return server.server_address[1]

    def close(self) -> None:
        for server in self._servers:
            server.shutdown()
            server.server_close()

    def url(self, path: str, host: str = "media.test") -> str:
        return "http://%s:%d%s" % (host, self.http_port, path)

    def tls_url(self, path: str, host: str = "media.test") -> str:
        return "https://%s:%d%s" % (host, self.tls_port, path)

    def resolve(self, host: str, port: int) -> List[ipaddress._BaseAddress]:
        if host not in self.names:
            raise socket.gaierror(socket.EAI_NONAME, "unknown test host")
        return list(self.names[host])

    def connect(self, address, port: int, timeout: float) -> socket.socket:
        self.connections.append((str(address), port))
        port = self.port_map.get(port, port)
        return socket.create_connection(("127.0.0.1", port), timeout=timeout)

    def tls_context(self) -> ssl.SSLContext:
        return ssl.create_default_context(
            cafile=os.path.join(TLS_DIR, "ca.pem")
        )
