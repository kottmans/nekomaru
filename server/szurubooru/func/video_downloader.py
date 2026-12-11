"""yt-dlp in a bubblewrap sandbox whose only way out is a checking proxy.

SEC-001 as amended after review round 2: yt-dlp, its relay and every process
they start run in new user, network, mount, PID, IPC, UTS and cgroup
namespaces, with a root holding only read-only binds of what yt-dlp needs, a
cleared environment and no inherited descriptors. The only socket inside is
the downloader proxy's, which accepts CONNECT and absolute-form http on ports
80 and 443 and applies the guarded fetch's destination rules. A probe in the
identical sandbox must pass before yt-dlp runs; otherwise it does not run.
bubblewrap is asked for every namespace outright, so it refuses to start
rather than run with fewer, and the probe confirms each from outside.
"""

import json
import logging
import os
import re
import select
import shutil
import signal
import socket
import subprocess
import sysconfig
import tempfile
import threading
import time
from typing import (
    Callable,
    Container,
    Dict,
    Iterable,
    List,
    Optional,
    Set,
    Tuple,
)

from szurubooru import config
from szurubooru.func import fetch, sources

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
PYTHON = "/usr/bin/python3"
STARTED_MARKER = b"nk-sandbox-started"
NAMESPACES = ("user", "net", "mnt", "pid", "ipc", "uts", "cgroup")


class Unavailable(fetch.DownloadError):
    def __init__(self) -> None:
        super().__init__(
            "The video downloader is not available on this instance."
        )


class ExtractionError(fetch.DownloadError):
    def __init__(self) -> None:
        super().__init__("Could not extract content location from URL.")


class _StartFailed(Exception):
    """bubblewrap, or the relay inside the sandbox, did not start."""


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

    def _time_left(self) -> float:
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise socket.timeout("The proxy's deadline has passed.")
        return left

    def _send(self, sink: socket.socket, data: bytes) -> None:
        # sendall's timeout bounds the whole call, so a sink that stops
        # reading cannot hold the relay past the deadline.
        sink.settimeout(self._time_left())
        sink.sendall(data)

    def _handle(self, client: socket.socket) -> None:
        upstream = None
        try:
            received = _read_head(client, self._time_left)
            if received is None:
                return _refuse(client, 400)
            head, extra = received
            request_line, _, rest = head.partition(b"\r\n")
            parts = request_line.decode("latin-1").split(" ")
            if len(parts) != 3:
                return _refuse(client, 400)
            method, target, version = parts
            if method == "CONNECT":
                authority = _connect_authority(target)
                if authority is None:
                    return _refuse(client, 400)
                upstream = self._open(authority.host, authority.port)
                if upstream is None:
                    return _refuse(client, 403)
                self._send(
                    client, b"HTTP/1.1 200 Connection established\r\n\r\n"
                )
                leftover = extra
            else:
                try:
                    parsed = fetch.parse_url(target)
                except fetch.DownloadError:
                    return _refuse(client, 403)
                if parsed.scheme != "http":
                    return _refuse(client, 403)
                # The fields are checked before any connection, so that the
                # receiving server cannot read the request differently from
                # this proxy (T-035).
                checked = _forwarded_fields(method, version, rest)
                if checked is None:
                    return _refuse(client, 400)
                headers, length = checked
                upstream = self._open(parsed.host, parsed.port)
                if upstream is None:
                    return _refuse(client, 403)
                # The request goes to the host that was checked, by name
                # too: the client's own Host fields are dropped.
                host = parsed.origin.split("://", 1)[1]
                leftover = (
                    ("%s %s %s\r\n" % (method, parsed.path, version)).encode(
                        "latin-1"
                    )
                    + ("Host: %s\r\n" % host).encode("ascii")
                    + b"".join(line + b"\r\n" for line in headers)
                    + b"Connection: close\r\n\r\n"
                    + extra[:length]
                )
                # Only the body the request declared goes on, nothing after
                # it, so the server reads one request (T-035-F002).
                body_left = length - len(extra[:length])
                self._relay(client, upstream, leftover, body_left)
                return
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
        if sources.extension_only_site(host):
            # yt-dlp runs only for link imports, which never send a request
            # to an extension-only site (T-033), wherever it is led.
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
        self,
        client: socket.socket,
        upstream: socket.socket,
        first: bytes,
        from_client: Optional[int] = None,
    ) -> None:
        """Move bytes both ways until the byte limit or the deadline.

        Each read asks for at most the bytes still allowed, so nothing
        beyond the limit is ever forwarded. With `from_client`, at most that
        many more bytes go from the client to the server; the client is then
        no longer read, and the server's answer still comes back.
        """
        if len(first) > self.byte_limit:
            return
        moved = len(first)
        if first:
            self._send(upstream, first)
        sockets = [client, upstream]
        if from_client == 0:
            sockets.remove(client)
        while moved < self.byte_limit:
            wait = min(self._time_left(), 1.0)
            readable, _, _ = select.select(sockets, [], [], wait)
            for source in readable:
                allowed = self.byte_limit - moved
                if source is client and from_client is not None:
                    allowed = min(allowed, from_client)
                if allowed <= 0:
                    return
                data = source.recv(min(65536, allowed))
                if not data:
                    return
                self._send(upstream if source is client else client, data)
                moved += len(data)
                if source is client and from_client is not None:
                    from_client -= len(data)
                    if from_client == 0:
                        sockets.remove(client)


# RFC 9112 section 5 and RFC 9110 section 5: a field is a token, a colon,
# optional blanks, a value of visible characters (and blanks between them),
# and optional blanks. No blank before the colon, no line folding, no
# control character.
_FIELD = re.compile(
    rb"([!#$%&'*+.^_`|~0-9A-Za-z-]+):[ \t]*"
    rb"((?:[\x21-\x7e\x80-\xff](?:[ \t\x21-\x7e\x80-\xff]*"
    rb"[\x21-\x7e\x80-\xff])?)?)[ \t]*"
)
_TOKEN = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
# Fields this proxy sets itself, or that describe its own connection.
_DROPPED = (
    b"host",
    b"connection",
    b"proxy-connection",
    b"proxy-authorization",
)


def _forwarded_fields(
    method: str, version: str, block: bytes
) -> Optional[Tuple[List[bytes], int]]:
    """The header field lines a plain request is forwarded with and the
    length of its body (0 without one), or None when the request is
    malformed or its framing ambiguous (T-035)."""
    if not _TOKEN.fullmatch(method) or version not in ("HTTP/1.0", "HTTP/1.1"):
        return None
    forwarded = []
    lengths = 0
    length = 0
    for line in block.split(b"\r\n"):
        if not line:
            continue
        match = _FIELD.fullmatch(line)
        if not match:
            return None
        name = match.group(1).lower()
        if name == b"transfer-encoding":
            # Only a length frames a body this proxy relays.
            return None
        if name == b"content-length":
            lengths += 1
            if lengths > 1 or not match.group(2).isdigit():
                return None
            length = int(match.group(2))
        if name in _DROPPED or name.startswith(b"proxy-"):
            continue
        # Sent in one form: the name, a colon, a blank and the trimmed value.
        forwarded.append(match.group(1) + b": " + match.group(2))
    return forwarded, length


def _connect_authority(target: str) -> Optional[fetch.Target]:
    """The host and port a CONNECT request names, read as the guarded fetch
    reads a URL's authority (T-035), or None. The port must be given."""
    if not re.fullmatch(r"[^/?#@\s]+:\d{1,5}", target):
        return None
    try:
        return fetch.parse_url("https://%s/" % target)
    except fetch.DownloadError:
        return None


def _read_head(
    client: socket.socket, time_left: Callable[[], float]
) -> Optional[Tuple[bytes, bytes]]:
    """The request head, and any bytes the client sent after it.

    The time left is set before every receive, so a head that trickles in
    ends at the deadline.
    """
    data = b""
    while b"\r\n\r\n" not in data:
        client.settimeout(time_left())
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


_LDD_PATH = re.compile(r"(?:=>\s*)?(/\S+)\s+\(0x")
_LDD_RELOCATION_ERROR = re.compile(r"^Error relocating .+: symbol not found$")
_LDD_MISSING = re.compile(
    r"^Error loading shared library ([^/\s]+): No such file or directory "
    r"\(needed by (/\S+)\)$"
)


def _accepted_ldd_error(line: str, covered: Container[str]) -> bool:
    if _LDD_RELOCATION_ERROR.match(line):
        return True
    # A library a wheel bundles beside the one that needs it: Python finds it
    # there through the extension module's run path. Accepted only when that
    # library is itself covered: bound with a directory bound whole, and
    # scanned, so its own libraries are listed.
    missing = _LDD_MISSING.match(line)
    if missing is None:
        return False
    # The path as the loader spelled it. Normalizing it could cross a
    # symbolic link followed by "..", which the loader resolved elsewhere.
    needing = missing.group(2)
    return (
        needing == os.path.normpath(needing)
        and os.path.join(os.path.dirname(needing), missing.group(1)) in covered
    )


def _shared_libraries(
    path: str, covered: Container[str] = frozenset()
) -> Optional[List[str]]:
    """The shared libraries ldd lists for path; None if the list may be
    incomplete.

    musl's ldd also relocates the file on its own. A Python extension module
    then lacks the interpreter's symbols, so ldd exits nonzero, but only
    after listing every library it loaded. Scanned on its own, a library a
    wheel bundles cannot find the bundled libraries beside it either. That
    error is accepted only when ldd names the needing library by a
    normalized path and the missing one beside it is in covered: the files
    scanned from the directories bound whole with no symbolic link in their
    path. Those two errors are the only failures accepted. Any other, and a
    library listed as not found, may leave the list incomplete. The paths
    are as ldd spelled them.
    """
    try:
        listed = subprocess.run(
            ["ldd", path],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = listed.stdout.decode("utf-8", "replace")
    errors = [
        line.strip()
        for line in listed.stderr.decode("utf-8", "replace").splitlines()
        if line.strip()
    ]
    if not all(_accepted_ldd_error(line, covered) for line in errors):
        return None
    if listed.returncode != 0 and not errors:
        return None
    if "not found" in out:
        return None
    return _LDD_PATH.findall(out)


_binds: Dict[str, Tuple[Tuple[str, str], ...]] = {}


def _within(path: str, directories: Iterable[str]) -> bool:
    return any(
        path.startswith(directory + os.sep) for directory in directories
    )


# Mounted over the runtime's binds in the sandbox (_bwrap_command); a test
# keeps the two in step.
_MOUNTED_AFTER = (
    "/etc/ssl/certs",
    "/etc/ssl/cert.pem",
    "/dev",
    "/tmp",
    SANDBOX_DIR,
)


def _hidden(path: str) -> bool:
    """Whether a mount made after the runtime's binds covers path."""
    return path in _MOUNTED_AFTER or _within(path, _MOUNTED_AFTER)


def _opens_alike(
    spelled: str,
    directories: List[str],
    files: Container[str],
    present: Container[str],
) -> bool:
    """Whether the loader, given spelled, opens the same file here and in the
    sandbox.

    The sandbox has a symbolic link only where a directory bound whole holds
    one, so spelled may pass through none. Only its last part may be a link
    here, and only to a file bound on its own, which bubblewrap resolves as
    it binds it. Every directory spelled passes through, one it leaves by
    ".." included, must be a real directory here and present in the
    sandbox: a directory bound whole or inside one, or a parent bubblewrap
    makes for a bind. A directory or file a later mount covers is not
    present.
    """
    parts = [part for part in spelled.split("/") if part not in ("", ".")]
    if not spelled.startswith("/") or not parts or parts[-1] == "..":
        return False
    current = "/"
    for part in parts[:-1]:
        if part == "..":
            current = os.path.dirname(current)
            continue
        current = os.path.join(current, part)
        if _hidden(current):
            return False
        if os.path.islink(current) or not os.path.isdir(current):
            return False
        if current not in present and not _within(current, directories):
            return False
    target = os.path.join(current, parts[-1])
    if _hidden(target):
        return False
    if _within(target, directories):
        return os.path.isfile(target) and not os.path.islink(target)
    return target in files


def _runtime_binds() -> Tuple[Tuple[str, str], ...]:
    """(source, destination) of what yt-dlp needs to run (SEC-001 point 2).

    The Python interpreter at a fixed path, its standard library and
    installed packages, and the shared libraries the interpreter and its
    extension modules load, as ldd lists them. A library ldd cannot list is
    left out, so a runtime that needs it fails the probe: closed. The result
    is kept once every ldd call succeeded, no later mount covers a bind, and
    every path ldd gave opens the same file in the sandbox.
    """
    if "kept" in _binds:
        return _binds["kept"]
    paths = sysconfig.get_paths()
    directories: List[str] = []
    for key in ("stdlib", "platstdlib", "purelib", "platlib"):
        directory = os.path.realpath(paths[key])
        if os.path.isdir(directory) and not any(
            directory == kept or directory.startswith(kept + os.sep)
            for kept in directories
        ):
            directories.append(directory)
    interpreter = os.path.realpath(PYTHON)
    modules: List[str] = []
    for directory in directories:
        for root, _dirs, files in os.walk(directory):
            modules.extend(
                os.path.join(root, name)
                for name in sorted(files)
                if name.endswith(".so") or ".so." in name
            )
    # Present in the sandbox at the same path and scanned below: no later
    # mount covers it, and no symbolic link is anywhere in the path, so it
    # resolves inside the sandbox exactly as it does here.
    covered = frozenset(
        module
        for module in modules
        if not _hidden(module)
        and not os.path.islink(module)
        and os.path.realpath(module) == module
    )
    libraries: List[str] = []
    spellings: Set[str] = set()
    complete = True
    for binary in [interpreter] + modules:
        listed = _shared_libraries(binary, covered)
        if listed is None:
            complete = False
            continue
        spellings.update(listed)
        for spelled in listed:
            library = os.path.normpath(spelled)
            inside = _within(library, directories)
            if not inside and library not in libraries:
                if os.path.exists(library):
                    libraries.append(library)
    binds = [(interpreter, PYTHON)]
    binds += [(directory, directory) for directory in directories]
    binds += [(library, library) for library in sorted(libraries)]
    if any(_hidden(destination) for _source, destination in binds):
        complete = False
    if complete:
        present = set(directories)
        for _source, destination in binds:
            parent = os.path.dirname(destination)
            while parent not in present:
                present.add(parent)
                parent = os.path.dirname(parent)
        files = frozenset(libraries)
        complete = all(
            _opens_alike(spelled, directories, files, present)
            for spelled in sorted(spellings)
        )
    if complete:
        _binds["kept"] = tuple(binds)
    return tuple(binds)


def _bwrap_command(
    proxy: Proxy, command: List[str], info_fd: Optional[int] = None
) -> List[str]:
    args = [
        "bwrap",
        # Each namespace outright: --unshare-all would accept a sandbox
        # without the user or cgroup namespace where those are refused.
        "--unshare-user",
        "--unshare-net",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--unshare-cgroup",
        "--die-with-parent",
        "--new-session",
        "--cap-drop",
        "ALL",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin",
        "--setenv",
        "HOME",
        "/tmp",
        "--setenv",
        "LANG",
        "C.UTF-8",
    ]
    for source, destination in _runtime_binds():
        args += ["--ro-bind", source, destination]
    args += [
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
    ]
    if info_fd is not None:
        args += ["--info-fd", str(info_fd)]
    args += ["--", PYTHON, "-I", SANDBOX_DIR + "/relay.py"]
    return args + command


def _read_info(fd: int, deadline: float) -> dict:
    """bubblewrap's --info-fd report, which it writes once and closes."""
    data = b""
    while True:
        left = deadline - time.monotonic()
        if left <= 0:
            raise _StartFailed()
        readable, _, _ = select.select([fd], [], [], left)
        if not readable:
            raise _StartFailed()
        chunk = os.read(fd, 4096)
        if not chunk:
            break
        data += chunk
        if len(data) > 65536:
            raise _StartFailed()
    try:
        return json.loads(data.decode("utf-8"))
    except ValueError:
        raise _StartFailed() from None


def _kill(process: subprocess.Popen) -> bytes:
    """Kill the sandbox's process group; return what it wrote to stderr."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    _out, err = process.communicate()
    return err or b""


def _namespaces(pid: str) -> Dict[str, str]:
    return {
        name: os.readlink("/proc/%s/ns/%s" % (pid, name))
        for name in NAMESPACES
    }


def _run(
    command: List[str],
    limit: float,
    env: Dict[str, str],
    check_namespaces: bool = False,
) -> str:
    """Run a relay command in the sandbox and return its standard output.

    Raises _StartFailed when the sandbox did not start, including when time
    ran out before the relay wrote its start marker, and, with
    check_namespaces, when its process shares any namespace with this one.
    The probe holds its process open on standard input for that check.
    """
    deadline = time.monotonic() + limit
    proxy = Proxy(deadline)
    info_read = info_write = None
    try:
        if check_namespaces:
            info_read, info_write = os.pipe()
        try:
            process = subprocess.Popen(
                _bwrap_command(proxy, command, info_write),
                stdin=(
                    subprocess.PIPE if check_namespaces else subprocess.DEVNULL
                ),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                close_fds=True,
                pass_fds=(info_write,) if check_namespaces else (),
                start_new_session=True,
                env=env,
            )
        except OSError:
            raise _StartFailed() from None
        try:
            if check_namespaces:
                os.close(info_write)
                info_write = None
                try:
                    info = _read_info(info_read, deadline)
                    inside = _namespaces(str(int(info["child-pid"])))
                    outside = _namespaces("self")
                except (OSError, KeyError, TypeError, ValueError):
                    raise _StartFailed() from None
                shared = [
                    name
                    for name in NAMESPACES
                    if inside[name] == outside[name]
                ]
                if shared:
                    logger.warning(
                        "Video downloader sandbox shares namespaces: %s",
                        ", ".join(shared),
                    )
                    raise _StartFailed()
            left = max(0.1, deadline - time.monotonic())
            out, err = process.communicate(
                input=b"" if check_namespaces else None, timeout=left
            )
        except subprocess.TimeoutExpired:
            # Out of time before the relay started is a failed start too.
            if not _kill(process).startswith(STARTED_MARKER):
                raise _StartFailed() from None
            raise ExtractionError() from None
        except _StartFailed:
            _kill(process)
            raise
        if not err.startswith(STARTED_MARKER):
            raise _StartFailed()
        if process.returncode != 0:
            raise ExtractionError()
        return out.decode("utf-8", "replace")
    finally:
        for fd in (info_read, info_write):
            if fd is not None:
                os.close(fd)
        proxy.close()


def _base_env() -> Dict[str, str]:
    return {"PATH": "/usr/bin"}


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
        out = _run(
            ["probe", json.dumps(spec)],
            PROBE_LIMIT,
            env,
            check_namespaces=True,
        )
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
    except (
        OSError,
        ValueError,
        IndexError,
        _StartFailed,
        fetch.DownloadError,
    ):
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


def _invalidate() -> None:
    """After a passed probe, a sandbox that fails to start disables yt-dlp
    until the next probe is due (SEC-001 point 5)."""
    with _lock:
        _state["available"] = False
        _state["checked_at"] = time.monotonic()
    logger.warning("Video downloader sandbox could not be started.")


def extract_url(url: str) -> str:
    """The media URL yt-dlp finds for a page, from inside the sandbox."""
    fetch.parse_url(url)
    if not available():
        raise Unavailable()
    command = [
        "run",
        "--",
        PYTHON,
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
    try:
        out = _run(command, PROCESS_LIMIT, _base_env())
    except _StartFailed:
        _invalidate()
        raise Unavailable() from None
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    if not lines:
        raise ExtractionError()
    return lines[0]
