"""yt-dlp in a bubblewrap sandbox whose only way out is a checking proxy.

SEC-001 as amended after review round 2: yt-dlp, its relay and every process
they start run in new user, network, mount, PID, IPC, UTS and cgroup
namespaces, with a root holding only read-only binds of what yt-dlp needs, a
cleared environment and no inherited descriptors. The only socket inside is
the downloader proxy's, which accepts CONNECT and absolute-form http on ports
80 and 443 and applies the guarded fetch's destination rules. A probe in the
identical sandbox must pass before yt-dlp runs; otherwise it does not run.
"""

import json
import logging
import os
import select
import shutil
import signal
import socket
import subprocess
import tempfile
import threading
import time
from typing import Dict, List, Optional, Tuple

from szurubooru import config
from szurubooru.func import fetch

logger = logging.getLogger(__name__)

PROCESS_LIMIT = 60.0
PROBE_LIMIT = 20.0
MAX_TUNNELS = 8
ALLOWED_PORTS = (80, 443)
HEAD_LIMIT = 16384
RECHECK_AFTER = 300.0
TMP_SIZE = 64 * 1024 * 1024
RELAY_SCRIPT = os.path.join(os.path.dirname(__file__), "sandbox_relay.py")
SANDBOX_DIR = "/run/nk"


class Unavailable(fetch.DownloadError):
    def __init__(self) -> None:
        super().__init__(
            "The video downloader is not available on this instance."
        )


class ExtractionError(fetch.DownloadError):
    def __init__(self) -> None:
        super().__init__("Could not extract content location from URL.")


# --- The downloader proxy --------------------------------------------------


class Proxy:
    """A proxy on a Unix socket in a private directory, for one sandbox run."""

    def __init__(self, deadline: float) -> None:
        self.deadline = deadline
        self.byte_limit = (
            int((config.config or {}).get("max_dl_filesize") or 25e6)
            + 1024 * 1024
        )
        self.directory = tempfile.mkdtemp(prefix="nk-proxy-")
        os.chmod(self.directory, 0o700)
        self.path = os.path.join(self.directory, "proxy.sock")
        self._listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._listener.bind(self.path)
        self._listener.listen(16)
        self._slots = threading.BoundedSemaphore(MAX_TUNNELS)
        self._closed = False
        threading.Thread(target=self._accept, daemon=True).start()

    def close(self) -> None:
        self._closed = True
        try:
            self._listener.close()
        finally:
            shutil.rmtree(self.directory, ignore_errors=True)

    def _accept(self) -> None:
        while not self._closed:
            try:
                client, _ = self._listener.accept()
            except OSError:
                return
            if not self._slots.acquire(blocking=False):
                _refuse(client, 503)
                continue
            threading.Thread(
                target=self._handle, args=(client,), daemon=True
            ).start()

    def _handle(self, client: socket.socket) -> None:
        upstream = None
        try:
            client.settimeout(max(0.1, self.deadline - time.monotonic()))
            received = _read_head(client)
            if received is None:
                return _refuse(client, 400)
            head, extra = received
            request_line, _, rest = head.partition(b"\r\n")
            parts = request_line.decode("latin-1").split(" ")
            if len(parts) != 3:
                return _refuse(client, 400)
            method, target, version = parts
            if method == "CONNECT":
                host, _, port_text = target.rpartition(":")
                host = host.strip("[]").lower()
                if not port_text.isdigit() or not host:
                    return _refuse(client, 400)
                port = int(port_text)
                upstream = self._open(host, port)
                if upstream is None:
                    return _refuse(client, 403)
                client.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
                leftover = extra
            else:
                try:
                    parsed = fetch.parse_url(target)
                except fetch.DownloadError:
                    return _refuse(client, 403)
                if parsed.scheme != "http":
                    return _refuse(client, 403)
                upstream = self._open(parsed.host, parsed.port)
                if upstream is None:
                    return _refuse(client, 403)
                headers = [
                    line
                    for line in rest.split(b"\r\n")
                    if line
                    and not line.lower().startswith(b"proxy-")
                    and not line.lower().startswith(b"connection:")
                ]
                leftover = (
                    ("%s %s %s\r\n" % (method, parsed.path, version)).encode(
                        "latin-1"
                    )
                    + b"\r\n".join(headers)
                    + b"\r\nConnection: close\r\n\r\n"
                    + extra
                )
            self._relay(client, upstream, leftover)
        except (OSError, ValueError, UnicodeError):
            pass
        finally:
            for sock in (client, upstream):
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass
            self._slots.release()

    def _open(self, host: str, port: int) -> Optional[socket.socket]:
        if port not in ALLOWED_PORTS:
            return None
        try:
            addresses = fetch.resolve(host, port, self.deadline)
            timeout = min(
                fetch.CONNECT_TIMEOUT,
                max(0.1, self.deadline - time.monotonic()),
            )
            return fetch.connector(addresses[0], port, timeout)
        except (fetch.DownloadError, OSError):
            return None

    def _relay(
        self, client: socket.socket, upstream: socket.socket, first: bytes
    ) -> None:
        moved = 0
        if first:
            upstream.sendall(first)
            moved += len(first)
        sockets = [client, upstream]
        while moved <= self.byte_limit:
            left = self.deadline - time.monotonic()
            if left <= 0:
                return
            readable, _, _ = select.select(sockets, [], [], min(left, 1.0))
            for source in readable:
                data = source.recv(65536)
                if not data:
                    return
                sink = upstream if source is client else client
                sink.sendall(data)
                moved += len(data)


def _read_head(client: socket.socket) -> Optional[Tuple[bytes, bytes]]:
    """The request head, and any bytes the client sent after it."""
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = client.recv(4096)
        if not chunk:
            return None
        data += chunk
        if len(data) > HEAD_LIMIT:
            return None
    head, _, extra = data.partition(b"\r\n\r\n")
    return head, extra


def _refuse(client: socket.socket, status: int) -> None:
    reasons = {400: "Bad Request", 403: "Forbidden", 503: "Busy"}
    try:
        client.sendall(
            b"HTTP/1.1 %d %s\r\nConnection: close\r\n\r\n"
            % (status, reasons[status].encode())
        )
    except OSError:
        pass


# --- The sandbox -----------------------------------------------------------


def _bwrap_command(proxy: Proxy, command: List[str]) -> List[str]:
    args = [
        "bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--cap-drop",
        "ALL",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin:/bin",
        "--setenv",
        "HOME",
        "/tmp",
        "--setenv",
        "LANG",
        "C.UTF-8",
        "--ro-bind",
        "/usr",
        "/usr",
        "--ro-bind",
        "/lib",
        "/lib",
        "--ro-bind",
        "/bin",
        "/bin",
        "--ro-bind",
        "/etc/ssl/certs",
        "/etc/ssl/certs",
        "--symlink",
        "certs/ca-certificates.crt",
        "/etc/ssl/cert.pem",
        # Only the device nodes Python and yt-dlp need; mounting a new /dev
        # (devpts) is refused in rootless containers.
        "--dir",
        "/dev",
        "--dev-bind",
        "/dev/null",
        "/dev/null",
        "--dev-bind",
        "/dev/zero",
        "/dev/zero",
        "--dev-bind",
        "/dev/random",
        "/dev/random",
        "--dev-bind",
        "/dev/urandom",
        "/dev/urandom",
        "--size",
        str(TMP_SIZE),
        "--tmpfs",
        "/tmp",
        "--dir",
        SANDBOX_DIR,
        "--ro-bind",
        RELAY_SCRIPT,
        SANDBOX_DIR + "/relay.py",
        "--bind",
        proxy.path,
        SANDBOX_DIR + "/proxy.sock",
        "--chdir",
        "/tmp",
        "--",
        "/usr/bin/python3",
        "-I",
        SANDBOX_DIR + "/relay.py",
    ]
    return args + command


def _run(command: List[str], limit: float, env: Dict[str, str]) -> str:
    """Run a relay command in the sandbox and return its standard output."""
    deadline = time.monotonic() + limit
    proxy = Proxy(deadline)
    try:
        process = subprocess.Popen(
            _bwrap_command(proxy, command),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            close_fds=True,
            start_new_session=True,
            env=env,
        )
        try:
            out, _err = process.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise ExtractionError() from None
        if process.returncode != 0:
            raise ExtractionError()
        return out.decode("utf-8", "replace")
    finally:
        proxy.close()


def _base_env() -> Dict[str, str]:
    return {"PATH": "/usr/bin:/bin"}


_lock = threading.Lock()
_state: Dict[str, object] = {"available": None, "checked_at": 0.0}


def probe() -> bool:
    """Check the sandbox from inside with synthetic canaries; fail closed."""
    canary_dir = tempfile.mkdtemp(prefix="nk-canary-")
    canary_paths = [canary_dir, os.getcwd(), os.path.dirname(__file__)]
    data_dir = (config.config or {}).get("data_dir")
    if data_dir:
        canary_paths.append(os.path.abspath(data_dir))
    canary_file = os.path.join(canary_dir, "canary")
    canary_socket = os.path.join(canary_dir, "canary.sock")
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    held = None
    try:
        with open(canary_file, "w") as handle:
            handle.write("canary")
        canary_paths.append(canary_file)
        listener.bind(canary_socket)
        listener.listen(1)
        held = os.open(canary_file, os.O_RDONLY)
        os.set_inheritable(held, True)
        env = _base_env()
        env["NK_CANARY"] = "canary"
        spec = {
            "canary_paths": canary_paths,
            "canary_socket": canary_socket,
            "canary_env": "NK_CANARY",
            "canary_fds": [held],
        }
        out = _run(["probe", json.dumps(spec)], PROBE_LIMIT, env)
        result = json.loads(out.strip().splitlines()[-1])
        passed = (
            result.get("interfaces") == ["lo"]
            and result.get("direct_ipv4") is False
            and result.get("direct_ipv6") is False
            and result.get("visible_paths") == []
            and result.get("canary_socket") is False
            and result.get("canary_env") is False
            and result.get("open_fds") == []
            and result.get("proxy_socket") is True
        )
        if not passed:
            logger.warning("Video downloader sandbox probe failed checks.")
        return passed
    except (OSError, ValueError, IndexError, fetch.DownloadError):
        logger.warning("Video downloader sandbox could not be started.")
        return False
    finally:
        if held is not None:
            os.close(held)
        listener.close()
        shutil.rmtree(canary_dir, ignore_errors=True)


def available() -> bool:
    """Whether the sandbox passed its probe, probing when due."""
    with _lock:
        due = _state["available"] is None or (
            _state["available"] is False
            and time.monotonic() - float(_state["checked_at"]) > RECHECK_AFTER
        )
        if due:
            _state["available"] = probe()
            _state["checked_at"] = time.monotonic()
        return bool(_state["available"])


def known_available() -> bool:
    """The last probe's result, without probing."""
    return bool(_state["available"])


def extract_url(url: str) -> str:
    """The media URL yt-dlp finds for a page, from inside the sandbox."""
    fetch.parse_url(url)
    if not available():
        raise Unavailable()
    command = [
        "run",
        "--",
        "/usr/bin/python3",
        "-I",
        "-m",
        "yt_dlp",
        "--ignore-config",
        "--no-cache-dir",
        "--no-playlist",
        "--format",
        "best",
        "--socket-timeout",
        "20",
        "--proxy",
        "http://127.0.0.1:3128",
    ]
    user_agent = (config.config or {}).get("user_agent")
    if user_agent:
        command += ["--user-agent", user_agent]
    command += ["--get-url", "--", url]
    out = _run(command, PROCESS_LIMIT, _base_env())
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    if not lines:
        raise ExtractionError()
    return lines[0]
