"""The yt-dlp sandbox and its proxy (T-008, SEC-001 as amended)."""

import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from unittest.mock import patch

import pytest

from szurubooru.func import fetch, video_downloader
from szurubooru.tests.fake_web import Route

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector({"user_agent": None, "max_dl_filesize": 1000})


@pytest.fixture
def proxy(fake_web, monkeypatch):
    """A proxy whose ports 80 and 443 reach the fixture's plain server."""

    def connect(address, port, timeout):
        fake_web.connections.append((str(address), port))
        return socket.create_connection(
            ("127.0.0.1", fake_web.http_port), timeout=timeout
        )

    monkeypatch.setattr(fetch, "connector", connect)
    instance = video_downloader.Proxy(time.monotonic() + 5)
    yield instance
    instance.close()


def _ask(proxy, request: bytes, read_all=True) -> bytes:
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(5)
    client.connect(proxy.path)
    client.sendall(request)
    data = b""
    try:
        while True:
            chunk = client.recv(65536)
            if not chunk:
                break
            data += chunk
            if not read_all and b"\r\n\r\n" in data:
                break
    except socket.timeout:
        pass
    client.close()
    return data


# --- The proxy -------------------------------------------------------------


def test_proxy_tunnels_to_a_public_destination(proxy, fake_web):
    fake_web.routes["/a.png"] = Route(body=PNG)

    answer = _ask(
        proxy,
        b"CONNECT media.test:80 HTTP/1.1\r\nHost: media.test:80\r\n\r\n"
        b"GET /a.png HTTP/1.1\r\nHost: media.test\r\n"
        b"Connection: close\r\n\r\n",
    )

    assert answer.startswith(b"HTTP/1.1 200 Connection established")
    assert answer.endswith(PNG)


def test_proxy_forwards_plain_http_to_a_public_destination(proxy, fake_web):
    fake_web.routes["/a.png"] = Route(body=PNG)

    answer = _ask(
        proxy,
        b"GET http://media.test/a.png HTTP/1.1\r\nHost: media.test\r\n"
        b"Proxy-Authorization: x\r\n\r\n",
    )

    assert answer.startswith(b"HTTP/1.1 200")
    assert answer.endswith(PNG)
    assert "Proxy-Authorization" not in fake_web.requests[0]["headers"]


@pytest.mark.parametrize(
    "request_line",
    [
        b"CONNECT 127.0.0.1:443 HTTP/1.1",
        b"CONNECT [::1]:443 HTTP/1.1",
        b"CONNECT 169.254.169.254:80 HTTP/1.1",
        b"CONNECT media.test:8443 HTTP/1.1",
        b"CONNECT media.test:22 HTTP/1.1",
        b"GET http://127.0.0.1/ HTTP/1.1",
        b"GET https://media.test/ HTTP/1.1",
        b"GET http://media.test:8080/ HTTP/1.1",
        b"GET file:///etc/passwd HTTP/1.1",
        b"GARBAGE",
    ],
)
def test_proxy_refuses_other_destinations_and_ports(
    proxy, fake_web, request_line
):
    answer = _ask(proxy, request_line + b"\r\nHost: x\r\n\r\n")

    assert answer.startswith(b"HTTP/1.1 403") or answer.startswith(
        b"HTTP/1.1 400"
    )
    assert fake_web.connections == []


@pytest.mark.parametrize(
    "request_line",
    [
        b"CONNECT www.pixiv.net:443 HTTP/1.1",
        b"CONNECT WWW.PIXIV.NET.:443 HTTP/1.1",
        b"CONNECT gelbooru.com:80 HTTP/1.1",
        b"GET http://gelbooru.com./index.php HTTP/1.1",
        b"GET http://pixiv.net/artworks/1 HTTP/1.1",
    ],
)
def test_proxy_refuses_extension_only_sites(proxy, fake_web, request_line):
    # yt-dlp runs only for link imports, which never reach these (T-033),
    # even though they resolve to a public address here.
    for host in ("www.pixiv.net", "pixiv.net", "gelbooru.com"):
        for spelling in (host, host + "."):
            fake_web.names[spelling] = list(fake_web.names["media.test"])

    answer = _ask(proxy, request_line + b"\r\nHost: x\r\n\r\n")

    assert answer.startswith(b"HTTP/1.1 403")
    assert fake_web.connections == []


def test_proxy_sends_plain_http_to_the_checked_host_by_name(proxy, fake_web):
    # T-035: a Host header the client sent cannot name another host.
    fake_web.routes["/a.png"] = Route(body=PNG)

    answer = _ask(
        proxy,
        b"GET http://media.test/a.png HTTP/1.1\r\nHost: www.pixiv.net\r\n"
        b"User-Agent: test\r\nhost: gelbooru.com\r\n\r\n",
    )

    assert answer.startswith(b"HTTP/1.1 200")
    headers = fake_web.requests[0]["headers"]
    assert headers["Host"] == "media.test"
    assert headers["User-Agent"] == "test"
    assert not any(
        "pixiv" in value or "gelbooru" in value for value in headers.values()
    )


@pytest.mark.parametrize(
    "fields",
    [
        b"Host : www.pixiv.net\r\n",
        b"X-A: 1\r\n folded\r\n",
        b"NoColon\r\n",
        b"X-A: a\x00b\r\n",
        b"X(A): 1\r\n",
        b"X-A: 1\nHost: www.pixiv.net\r\n",
        b"X-A: 1\rHost: www.pixiv.net\r\n",
        b"Transfer-Encoding: chunked\r\n",
        b"Content-Length: 1\r\nContent-Length: 2\r\n",
        b"Content-Length: 1,1\r\n",
    ],
)
def test_proxy_refuses_a_plain_request_with_malformed_fields(
    proxy, fake_web, fields
):
    # T-035: the receiving server must not read the request differently.
    answer = _ask(
        proxy, b"GET http://media.test/a.png HTTP/1.1\r\n" + fields + b"\r\n"
    )

    assert answer.startswith(b"HTTP/1.1 400")
    assert fake_web.connections == []


@pytest.mark.parametrize(
    "request_line",
    [
        b"G(T http://media.test/a.png HTTP/1.1",
        b"GET http://media.test/a.png HTTP/2.0",
    ],
)
def test_proxy_refuses_a_malformed_request_line(proxy, fake_web, request_line):
    answer = _ask(proxy, request_line + b"\r\n\r\n")

    assert answer.startswith(b"HTTP/1.1 400")
    assert fake_web.connections == []


def test_proxy_forwards_well_formed_fields_and_a_length(proxy, fake_web):
    fake_web.routes["/a.png"] = Route(body=PNG)

    answer = _ask(
        proxy,
        b"GET http://media.test/a.png HTTP/1.1\r\nX-Empty:\r\n"
        b"User-Agent:  test agent \t\r\nContent-Length: 0\r\n\r\n",
    )

    assert answer.startswith(b"HTTP/1.1 200")
    headers = fake_web.requests[0]["headers"]
    assert headers["User-Agent"] == "test agent"
    assert headers["Host"] == "media.test"


@pytest.fixture
def raw_upstream(fake_web, monkeypatch):
    """A proxy whose connections reach a server that records every byte it
    receives, until the proxy stops sending, then answers."""
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    received = []

    def serve():
        upstream, _ = listener.accept()
        upstream.settimeout(0.5)
        data = b""
        try:
            while True:
                chunk = upstream.recv(65536)
                if not chunk:
                    break
                data += chunk
        except socket.timeout:
            pass
        received.append(data)
        upstream.sendall(
            b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n"
            b"Connection: close\r\n\r\nok"
        )
        upstream.close()

    threading.Thread(target=serve, daemon=True).start()
    monkeypatch.setattr(
        fetch,
        "connector",
        lambda address, port, timeout: socket.create_connection(
            listener.getsockname(), timeout=timeout
        ),
    )
    instance = video_downloader.Proxy(time.monotonic() + 5)
    yield instance, received
    instance.close()
    listener.close()


def test_proxy_forwards_only_the_declared_body(raw_upstream):
    # T-035-F002: bytes after the request's body never reach the server.
    proxy, received = raw_upstream

    answer = _ask(
        proxy,
        b"POST http://media.test/api HTTP/1.1\r\nContent-Length: 3\r\n\r\n"
        b"abcGET http://media.test/x HTTP/1.1\r\nHost: www.pixiv.net\r\n\r\n",
    )

    assert answer.endswith(b"ok")
    assert received[0].endswith(b"\r\n\r\nabc")
    assert b"pixiv" not in received[0] and received[0].count(b"HTTP/1.1") == 1


def test_proxy_forwards_no_body_without_a_length(raw_upstream):
    proxy, received = raw_upstream

    answer = _ask(
        proxy,
        b"GET http://media.test/a HTTP/1.1\r\n\r\n"
        b"GET http://media.test/b HTTP/1.1\r\nHost: www.pixiv.net\r\n\r\n",
    )

    assert answer.endswith(b"ok")
    assert received[0].endswith(b"Connection: close\r\n\r\n")
    assert b"/b" not in received[0] and b"pixiv" not in received[0]


def test_proxy_forwards_a_body_that_arrives_in_parts(raw_upstream):
    proxy, received = raw_upstream
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(5)
    client.connect(proxy.path)
    client.sendall(
        b"POST http://media.test/api HTTP/1.1\r\nContent-Length: 5\r\n\r\nhe"
    )
    time.sleep(0.2)
    client.sendall(b"llo")
    answer = b""
    while True:
        chunk = client.recv(65536)
        if not chunk:
            break
        answer += chunk
    client.close()

    assert answer.endswith(b"ok")
    assert received[0].endswith(b"\r\n\r\nhello")


def test_proxy_names_the_host_of_a_request_without_one(proxy, fake_web):
    fake_web.routes["/a.png"] = Route(body=PNG)

    answer = _ask(proxy, b"GET http://media.test:80/a.png HTTP/1.1\r\n\r\n")

    assert answer.startswith(b"HTTP/1.1 200")
    assert fake_web.requests[0]["headers"]["Host"] == "media.test"


@pytest.mark.parametrize(
    "request_line",
    [
        b"CONNECT user@media.test:80 HTTP/1.1",
        b"CONNECT media.test HTTP/1.1",
        b"CONNECT media.test:80/x HTTP/1.1",
        b"CONNECT :80 HTTP/1.1",
        b"CONNECT media.test:999999 HTTP/1.1",
    ],
)
def test_proxy_reads_a_connect_target_as_the_fetch_reads_one(
    proxy, fake_web, request_line
):
    # T-035: the target is an authority the guarded parser accepts, with its
    # port; anything else is refused before any connection.
    answer = _ask(proxy, request_line + b"\r\n\r\n")

    assert answer.startswith(b"HTTP/1.1 400")
    assert fake_web.connections == []


def test_proxy_tunnels_to_a_host_named_in_capitals(proxy, fake_web):
    fake_web.routes["/a.png"] = Route(body=PNG)

    answer = _ask(
        proxy,
        b"CONNECT MEDIA.TEST:80 HTTP/1.1\r\n\r\n"
        b"GET /a.png HTTP/1.1\r\nHost: media.test\r\n"
        b"Connection: close\r\n\r\n",
    )

    assert answer.startswith(b"HTTP/1.1 200 Connection established")
    assert answer.endswith(PNG)


def test_proxy_limits_the_bytes_of_a_tunnel(proxy, fake_web):
    big = b"x" * (proxy.byte_limit + 500_000)
    fake_web.routes["/big"] = Route(body=big)

    answer = _ask(
        proxy,
        b"CONNECT media.test:80 HTTP/1.1\r\n\r\n"
        b"GET /big HTTP/1.1\r\nHost: media.test\r\n\r\n",
    )

    assert len(answer) < len(big)


def test_proxy_forwards_no_byte_beyond_its_limit(proxy, fake_web):
    proxy.byte_limit = 10_000
    fake_web.routes["/big"] = Route(body=b"x" * 200_000)
    request = (
        b"CONNECT media.test:80 HTTP/1.1\r\n\r\n"
        b"GET /big HTTP/1.1\r\nHost: media.test\r\n\r\n"
    )
    established = b"HTTP/1.1 200 Connection established\r\n\r\n"

    answer = _ask(proxy, request)

    assert answer.startswith(established)
    forwarded = len(request.partition(b"\r\n\r\n")[2])
    assert len(answer) - len(established) <= proxy.byte_limit - forwarded


def test_proxy_ends_a_trickling_request_head_at_its_deadline(fake_web):
    short = video_downloader.Proxy(time.monotonic() + 1)
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(0.1)
    client.connect(short.path)
    started = time.monotonic()
    closed_after = None
    try:
        # One byte at a time, each well within any per-receive timeout.
        for byte in b"CONNECT media.test:80 HTTP/1.1\r\nX-Pad: " + b"x" * 60:
            try:
                client.sendall(bytes([byte]))
                if client.recv(1) == b"":
                    closed_after = time.monotonic() - started
                    break
            except socket.timeout:
                pass
            except OSError:
                closed_after = time.monotonic() - started
                break
    finally:
        client.close()
        short.close()
    assert closed_after is not None and closed_after < 2


def test_proxy_bounds_each_write_by_the_time_left():
    class Sink:
        timeouts = []

        def settimeout(self, value):
            self.timeouts.append(value)

        def sendall(self, data):
            pass

    instance = video_downloader.Proxy(time.monotonic() + 5)
    try:
        sink = Sink()
        instance._send(sink, b"x")
        assert 4 < sink.timeouts[-1] <= 5
        instance.deadline = time.monotonic() - 1
        with pytest.raises(socket.timeout):
            instance._send(sink, b"x")
    finally:
        instance.close()


def test_proxy_ends_tunnels_at_its_deadline(fake_web, monkeypatch):
    monkeypatch.setattr(
        fetch,
        "connector",
        lambda address, port, timeout: socket.create_connection(
            ("127.0.0.1", fake_web.http_port), timeout=timeout
        ),
    )
    fake_web.routes["/slow"] = Route(body=b"x", chunk_delay=0.2, chunks=50)
    short = video_downloader.Proxy(time.monotonic() + 1)
    try:
        started = time.monotonic()
        _ask(
            short,
            b"CONNECT media.test:80 HTTP/1.1\r\n\r\n"
            b"GET /slow HTTP/1.1\r\nHost: media.test\r\n\r\n",
        )
        assert time.monotonic() - started < 3
    finally:
        short.close()


def test_proxy_accepts_at_most_eight_tunnels(proxy, fake_web):
    fake_web.routes["/slow"] = Route(body=b"x", chunk_delay=0.3, chunks=10)
    clients = []
    for _ in range(video_downloader.MAX_TUNNELS):
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.connect(proxy.path)
        # A literal address, so the holders do not compete for the DNS pool.
        client.sendall(
            b"CONNECT 93.184.215.14:80 HTTP/1.1\r\n\r\n"
            b"GET /slow HTTP/1.1\r\nHost: media.test\r\n\r\n"
        )
        clients.append(client)
    time.sleep(0.5)
    try:
        answer = _ask(proxy, b"CONNECT media.test:80 HTTP/1.1\r\n\r\n")
        assert answer.startswith(b"HTTP/1.1 503")
    finally:
        for client in clients:
            client.close()


def test_proxy_directory_is_private_and_removed(fake_web):
    instance = video_downloader.Proxy(time.monotonic() + 1)
    import os
    import stat

    mode = stat.S_IMODE(os.stat(instance.directory).st_mode)
    instance.close()
    assert mode == 0o700
    assert not os.path.exists(instance.directory)


# --- Failing closed --------------------------------------------------------


@pytest.fixture
def fresh_state(monkeypatch):
    monkeypatch.setitem(video_downloader._state, "available", None)
    monkeypatch.setitem(video_downloader._state, "checked_at", 0.0)


def test_without_bubblewrap_the_downloader_is_unavailable(
    fresh_state, monkeypatch
):
    monkeypatch.setenv("PATH", "/nonexistent")
    with patch.object(
        video_downloader.subprocess,
        "Popen",
        side_effect=FileNotFoundError("bwrap"),
    ):
        assert video_downloader.available() is False
        with pytest.raises(video_downloader.Unavailable):
            video_downloader.extract_url("https://media.test/page")
    assert video_downloader.known_available() is False


GOOD = {
    "interfaces": ["lo"],
    "direct_ipv4": False,
    "direct_ipv6": False,
    "visible_paths": [],
    "canary_socket": False,
    "canary_env": False,
    "open_fds": [],
    "proxy_socket": True,
}


@pytest.mark.parametrize(
    "change",
    [
        {"interfaces": ["eth0", "lo"]},
        {"direct_ipv4": True},
        {"direct_ipv6": True},
        {"visible_paths": ["/data"]},
        {"canary_socket": True},
        {"canary_env": True},
        {"open_fds": [5]},
        {"proxy_socket": False},
    ],
)
def test_a_failed_probe_check_disables_the_downloader(fresh_state, change):
    with patch.object(
        video_downloader, "_run", return_value=json.dumps({**GOOD, **change})
    ):
        assert video_downloader.probe() is False


def test_a_passed_probe_enables_the_downloader(fresh_state):
    with patch.object(video_downloader, "_run", return_value=json.dumps(GOOD)):
        assert video_downloader.available() is True


def test_yt_dlp_ignores_configuration_and_gets_the_url_after_a_separator(
    fresh_state,
):
    with patch.object(video_downloader, "available", return_value=True):
        with patch.object(
            video_downloader,
            "_run",
            return_value="https://cdn.test/v.mp4\n",
        ) as run:
            url = video_downloader.extract_url("https://media.test/-v")
    command = run.call_args.args[0]
    assert url == "https://cdn.test/v.mp4"
    assert "--ignore-config" in command
    assert command[-2:] == ["--", "https://media.test/-v"]
    assert "--proxy" in command


def test_the_sandbox_asks_for_every_namespace_outright():
    proxy = video_downloader.Proxy(time.monotonic() + 1)
    try:
        command = video_downloader._bwrap_command(proxy, ["probe", "{}"])
    finally:
        proxy.close()
    for name in ("user", "net", "pid", "ipc", "uts", "cgroup"):
        assert "--unshare-%s" % name in command
    assert not [arg for arg in command if arg.endswith("-try")]
    assert "--unshare-all" not in command


def test_the_sandbox_binds_only_what_yt_dlp_needs(config_injector, tmpdir):
    proxy = video_downloader.Proxy(time.monotonic() + 1)
    try:
        command = video_downloader._bwrap_command(proxy, ["probe", "{}"])
    finally:
        proxy.close()
    separator = command.index("--")
    destinations = [
        command[index + 2]
        for index in range(separator)
        if command[index] in ("--ro-bind", "--bind", "--dev-bind")
    ]
    server_code = os.path.dirname(os.path.dirname(video_downloader.__file__))
    for destination in destinations:
        assert destination not in ("/", "/usr", "/lib", "/bin", "/etc")
        assert not destination.startswith(server_code + os.sep)
        assert not server_code.startswith(destination.rstrip("/") + os.sep)
    assert ("--ro-bind", video_downloader.RELAY_SCRIPT) == tuple(
        command[command.index(video_downloader.RELAY_SCRIPT) - 1 :][:2]
    )
    assert video_downloader.PYTHON in destinations


def test_a_sandbox_that_fails_to_start_after_a_passed_probe_disables_it(
    fresh_state,
):
    with patch.object(video_downloader, "_run", return_value=json.dumps(GOOD)):
        assert video_downloader.available() is True
    with patch.object(
        video_downloader, "_run", side_effect=video_downloader._StartFailed()
    ):
        with pytest.raises(video_downloader.Unavailable):
            video_downloader.extract_url("https://media.test/-v")
    assert video_downloader.known_available() is False
    with patch.object(video_downloader, "probe") as probe:
        assert video_downloader.available() is False
    probe.assert_not_called()


# A stand-in for bubblewrap that runs the probe's protocol without making
# any namespace: it reports its own process, which shares all of ours.
FAKE_BWRAP = """
import os, sys, time
fd = int(sys.argv[1])
if fd >= 0:
    os.write(fd, ('{"child-pid": %d}' % os.getpid()).encode())
    os.close(fd)
mode = sys.argv[3]
if mode in ("marker", "hang-after-marker"):
    sys.stderr.write("nk-sandbox-started\\n")
    sys.stderr.flush()
if mode.startswith("hang"):
    time.sleep(30)
print(sys.argv[2])
sys.stdout.flush()
sys.stdin.read()
"""


def _fake_bwrap(marker: str):
    def command(proxy, _command, info_fd=None):
        fd = -1 if info_fd is None else info_fd
        return [
            sys.executable,
            "-I",
            "-c",
            FAKE_BWRAP,
            str(fd),
            json.dumps(GOOD),
            marker,
        ]

    return command


def test_a_probe_whose_process_shares_namespaces_fails(fresh_state):
    with patch.object(
        video_downloader, "_bwrap_command", _fake_bwrap("marker")
    ):
        with pytest.raises(video_downloader._StartFailed):
            video_downloader._run(
                ["probe", "{}"], 10, {}, check_namespaces=True
            )
        assert video_downloader.probe() is False


def test_a_run_without_the_start_marker_counts_as_a_failed_start(
    fresh_state,
):
    with patch.object(
        video_downloader, "_bwrap_command", _fake_bwrap("silent")
    ):
        with pytest.raises(video_downloader._StartFailed):
            video_downloader._run(["run", "--", "true"], 10, {})


def test_running_out_of_time_before_the_start_marker_is_a_failed_start(
    fresh_state,
):
    with patch.object(
        video_downloader, "_bwrap_command", _fake_bwrap("hang-silent")
    ):
        with pytest.raises(video_downloader._StartFailed):
            video_downloader._run(["run", "--", "true"], 1, {})


def test_running_out_of_time_after_the_start_marker_is_an_extraction_error(
    fresh_state,
):
    with patch.object(
        video_downloader, "_bwrap_command", _fake_bwrap("hang-after-marker")
    ):
        with pytest.raises(video_downloader.ExtractionError):
            video_downloader._run(["run", "--", "true"], 1, {})


def test_a_start_that_runs_out_of_time_disables_the_downloader(
    fresh_state, monkeypatch
):
    with patch.object(video_downloader, "_run", return_value=json.dumps(GOOD)):
        assert video_downloader.available() is True
    monkeypatch.setattr(video_downloader, "PROCESS_LIMIT", 1)
    with patch.object(
        video_downloader, "_bwrap_command", _fake_bwrap("hang-silent")
    ):
        with pytest.raises(video_downloader.Unavailable):
            video_downloader.extract_url("https://media.test/-v")
    assert video_downloader.known_available() is False


def _ldd_answers(returncode, out, err):
    def run(args, **_kwargs):
        return subprocess.CompletedProcess(
            args, returncode, out.encode(), err.encode()
        )

    return run


LISTING = (
    "\t/lib/ld-musl-x86_64.so.1 (0x7f0000000000)\n"
    "\tlibffi.so.8 => /usr/lib/libffi.so.8 (0x7f0000001000)\n"
)


def test_ldd_relocation_errors_still_give_the_complete_list(monkeypatch):
    # musl's ldd on a Python extension module: every library listed, then
    # the interpreter's symbols missing.
    monkeypatch.setattr(
        video_downloader.subprocess,
        "run",
        _ldd_answers(
            127,
            LISTING,
            "Error relocating /x.so: PyObject_SelfIter: symbol not found\n"
            "Error relocating /x.so: _Py_NoneStruct: symbol not found\n",
        ),
    )
    assert video_downloader._shared_libraries("/x.so") == [
        "/lib/ld-musl-x86_64.so.1",
        "/usr/lib/libffi.so.8",
    ]


@pytest.mark.parametrize(
    "returncode,out,err",
    [
        # musl: a library the file needs is missing.
        (
            127,
            LISTING,
            "Error loading shared library libz.so.1: No such file or "
            "directory (needed by /x.so)\n",
        ),
        # musl: the file could not be read.
        (1, "", "/lib/ld-musl-x86_64.so.1: cannot load /x.so: I/O error\n"),
        # glibc: a library the file needs is missing.
        (0, LISTING + "\tlibz.so.1 => not found\n", ""),
        # A failure that explains nothing.
        (1, LISTING, ""),
    ],
)
def test_an_ldd_failure_leaves_the_list_incomplete(
    monkeypatch, returncode, out, err
):
    monkeypatch.setattr(
        video_downloader.subprocess,
        "run",
        _ldd_answers(returncode, out, err),
    )
    assert video_downloader._shared_libraries("/x.so") is None


def _missing_sibling(monkeypatch, tmpdir):
    needing = tmpdir.join("libheif-1.so.1")
    needing.write("")
    sibling = tmpdir.join("libde265-2.so.0")
    sibling.write("")
    monkeypatch.setattr(
        video_downloader.subprocess,
        "run",
        _ldd_answers(
            127,
            LISTING,
            "Error loading shared library libde265-2.so.0: No such file or "
            "directory (needed by %s)\n" % needing,
        ),
    )
    return str(needing), str(sibling)


def test_a_covered_library_beside_the_one_needing_it_is_no_failure(
    monkeypatch, tmpdir
):
    needing, sibling = _missing_sibling(monkeypatch, tmpdir)
    assert video_downloader._shared_libraries(
        needing, frozenset([sibling])
    ) == ["/lib/ld-musl-x86_64.so.1", "/usr/lib/libffi.so.8"]


def test_an_uncovered_library_beside_the_one_needing_it_is_a_failure(
    monkeypatch, tmpdir
):
    # The file exists, but nothing says the sandbox has it.
    needing, _sibling = _missing_sibling(monkeypatch, tmpdir)
    assert video_downloader._shared_libraries(needing) is None


def test_a_sibling_of_a_library_spelled_with_dot_dot_is_a_failure(
    monkeypatch, tmpdir
):
    # Read lexically, sub/.. names the covered sibling's directory; the
    # loader may have resolved it elsewhere.
    _needing, sibling = _missing_sibling(monkeypatch, tmpdir)
    spelled = os.path.join(str(tmpdir), "sub", "..", "libheif-1.so.1")
    monkeypatch.setattr(
        video_downloader.subprocess,
        "run",
        _ldd_answers(127, LISTING, _missing("libde265-2.so.0", spelled)),
    )
    assert (
        video_downloader._shared_libraries(spelled, frozenset([sibling]))
        is None
    )


def test_an_incomplete_library_scan_is_not_kept(monkeypatch):
    monkeypatch.setattr(video_downloader, "_binds", {})
    monkeypatch.setattr(
        video_downloader, "_shared_libraries", lambda *_args: None
    )
    video_downloader._runtime_binds()
    assert "kept" not in video_downloader._binds


def _fake_runtime(monkeypatch, tmpdir):
    """A runtime with its packages in site/ and a system library outside it.

    Returns site/ and outside/. Nothing here is under a later mount but
    mounted/.
    """
    tmpdir = tmpdir.realpath()
    site = tmpdir.mkdir("site")
    site.mkdir("pkg").join("_module.so").write("")
    bundled = site.mkdir("pkg.libs")
    bundled.join("libheif-1.so.1").write("")
    bundled.join("libde265-2.so.0").write("")
    outside = tmpdir.mkdir("outside")
    outside.mkdir("lib").join("libffi.so.8").write("")
    outside.mkdir("sub")
    interpreter = tmpdir.mkdir("bin").join("python3")
    interpreter.write("")
    monkeypatch.setattr(video_downloader, "PYTHON", str(interpreter))
    monkeypatch.setattr(
        video_downloader, "_MOUNTED_AFTER", (str(tmpdir.join("mounted")),)
    )
    monkeypatch.setattr(video_downloader, "_binds", {})
    monkeypatch.setattr(
        video_downloader.sysconfig,
        "get_paths",
        lambda: {
            key: str(site)
            for key in ("stdlib", "platstdlib", "purelib", "platlib")
        },
    )
    return str(site), str(outside)


def _missing(name, needing):
    return (
        "Error loading shared library %s: No such file or directory "
        "(needed by %s)\n" % (name, needing)
    )


def _scan(monkeypatch, site, outside, extra=(), errors=None):
    """Whether the scan is kept, and its binds.

    ldd gives every file the same listing, spelled the way the loader
    spells run paths, plus extra. libheif, scanned on its own, cannot find
    libde265 beside it, as in the shipped wheel layout; errors adds to that.
    """
    spellings = [
        os.path.join(outside, "lib", "..", "lib", "libffi.so.8"),
        os.path.join(site, "pkg", "..", "pkg.libs", "libheif-1.so.1"),
    ] + list(extra)
    listing = "".join(
        "\tlib%d.so => %s (0x7f00000%02d000)\n" % (index, spelled, index)
        for index, spelled in enumerate(spellings)
    )
    needing = os.path.join(site, "pkg.libs", "libheif-1.so.1")
    answers = {needing: _missing("libde265-2.so.0", needing)}
    answers.update(errors or {})

    def run(args, **_kwargs):
        error = answers.get(args[1], "")
        return subprocess.CompletedProcess(
            args, 127 if error else 0, listing.encode(), error.encode()
        )

    monkeypatch.setattr(video_downloader.subprocess, "run", run)
    binds = video_downloader._runtime_binds()
    return video_downloader._binds.get("kept") == binds, binds


def test_the_loader_spellings_of_a_wheel_layout_keep_the_scan(
    monkeypatch, tmpdir
):
    site, outside = _fake_runtime(monkeypatch, tmpdir)
    kept, binds = _scan(monkeypatch, site, outside)
    assert kept
    library = os.path.join(outside, "lib", "libffi.so.8")
    assert (library, library) in binds


def _touch(*parts):
    open(os.path.join(*parts), "w").close()
    return os.path.join(*parts)


def _sibling_linked_outside(site, outside, _mount):
    sibling = os.path.join(site, "pkg.libs", "libde265-2.so.0")
    os.remove(sibling)
    os.symlink(_touch(outside, "libde265-2.so.0"), sibling)
    return (), {}


def _sibling_linked_through_a_link_outside(site, outside, _mount):
    # The final file is in site/, but the way to it passes through a link
    # in outside/, which the sandbox lacks.
    sibling = os.path.join(site, "pkg.libs", "libde265-2.so.0")
    os.remove(sibling)
    os.mkdir(os.path.join(site, "store"))
    os.symlink(_touch(site, "store", "libde265-2.so.0"), outside + "/hop")
    os.symlink(outside + "/hop", sibling)
    return (), {}


def _needing_library_spelled_through_a_link(site, outside, _mount):
    # site/x/.. is outside/ here; read lexically it is site/, whose
    # pkg.libs holds a libde265.
    os.symlink(os.path.join(outside, "sub"), os.path.join(site, "x"))
    os.mkdir(os.path.join(outside, "pkg.libs"))
    _touch(outside, "pkg.libs", "libheif-1.so.1")
    needing = os.path.join(site, "x", "..", "pkg.libs", "libheif-1.so.1")
    module = os.path.join(site, "pkg", "_module.so")
    return (), {module: _missing("libde265-2.so.0", needing)}


def _library_spelled_through_a_link(site, outside, _mount):
    # site/x/../lib/libz.so.1 opens outside/lib/libz.so.1 here; in the
    # sandbox site/x leads nowhere.
    os.symlink(os.path.join(outside, "sub"), os.path.join(site, "x"))
    _touch(outside, "lib", "libz.so.1")
    return (os.path.join(site, "x", "..", "lib", "libz.so.1"),), {}


def _library_spelled_through_an_absent_directory(site, outside, _mount):
    # outside/sub is a real directory here, but no bind needs it.
    return (os.path.join(outside, "sub", "..", "lib", "libffi.so.8"),), {}


def _library_under_a_later_mount(site, outside, _mount):
    mounted = os.path.join(os.path.dirname(site), "mounted")
    os.mkdir(mounted)
    return (_touch(mounted, "libm.so.6"),), {}


def _library_spelled_through_a_later_mount(site, outside, mount):
    # The directory is in site/ here; in the sandbox a later mount covers it,
    # so the loader cannot leave it by "..".
    hidden = os.path.join(site, "hidden")
    os.makedirs(os.path.join(hidden, "sub"))
    mount(hidden)
    spelled = os.path.join(hidden, "sub", "..", "..", "pkg.libs")
    return (os.path.join(spelled, "libheif-1.so.1"),), {}


def _covered_sibling_under_a_later_mount(site, outside, mount):
    # libde265 passes its own scan here, but a later mount hides it.
    hidden = os.path.join(site, "hidden")
    os.mkdir(hidden)
    needing = _touch(hidden, "libheif-1.so.1")
    _touch(hidden, "libde265-2.so.0")
    mount(hidden)
    return (), {needing: _missing("libde265-2.so.0", needing)}


def _library_needing_an_unbound_sibling(site, outside, _mount):
    # A library bound on its own whose sibling exists but is bound by
    # nothing.
    _touch(outside, "lib", "libsibling.so.1")
    needing = os.path.join(outside, "lib", "libffi.so.8")
    module = os.path.join(site, "pkg", "_module.so")
    return (), {module: _missing("libsibling.so.1", needing)}


@pytest.mark.parametrize(
    "arrange",
    [
        _sibling_linked_outside,
        _sibling_linked_through_a_link_outside,
        _needing_library_spelled_through_a_link,
        _library_spelled_through_a_link,
        _library_spelled_through_an_absent_directory,
        _library_under_a_later_mount,
        _library_spelled_through_a_later_mount,
        _covered_sibling_under_a_later_mount,
        _library_needing_an_unbound_sibling,
    ],
)
def test_a_path_the_sandbox_cannot_resolve_leaves_the_scan_unkept(
    monkeypatch, tmpdir, arrange
):
    site, outside = _fake_runtime(monkeypatch, tmpdir)

    def mount(path):
        monkeypatch.setattr(
            video_downloader,
            "_MOUNTED_AFTER",
            video_downloader._MOUNTED_AFTER + (path,),
        )

    extra, errors = arrange(site, outside, mount)
    kept, _binds = _scan(monkeypatch, site, outside, extra, errors)
    assert not kept


def test_a_bind_a_later_mount_covers_leaves_the_scan_unkept(
    monkeypatch, tmpdir
):
    # No path ldd gives leads there, but the directory bound whole is gone.
    site, _outside = _fake_runtime(monkeypatch, tmpdir)
    monkeypatch.setattr(video_downloader, "_MOUNTED_AFTER", (site,))
    monkeypatch.setattr(
        video_downloader, "_shared_libraries", lambda *_args: []
    )
    video_downloader._runtime_binds()
    assert "kept" not in video_downloader._binds


def test_every_mount_after_the_runtime_binds_is_in_the_inventory(
    monkeypatch,
):
    runtime = ("/usr/bin/python3-runtime", video_downloader.PYTHON)
    monkeypatch.setattr(video_downloader, "_runtime_binds", lambda: (runtime,))
    proxy = video_downloader.Proxy(time.monotonic() + 1)
    try:
        command = video_downloader._bwrap_command(proxy, ["probe", "{}"], 5)
    finally:
        proxy.close()
    args = command[: command.index("--")]
    index = args.index(runtime[0]) + 2
    # The arguments each option takes; an option not named here fails the
    # test until it is.
    takes = {
        "--ro-bind": 2,
        "--bind": 2,
        "--dev-bind": 2,
        "--symlink": 2,
        "--dir": 1,
        "--tmpfs": 1,
        "--size": 1,
        "--chdir": 1,
        "--info-fd": 1,
    }
    mounts = ("--ro-bind", "--bind", "--dev-bind", "--symlink", "--dir")
    destinations = []
    while index < len(args):
        option = args[index]
        if option in mounts + ("--tmpfs",):
            destinations.append(args[index + takes[option]])
        index += takes[option] + 1
    assert "/tmp" in destinations
    for destination in destinations:
        assert video_downloader._hidden(destination), destination


@pytest.mark.skipif(not shutil.which("ldd"), reason="ldd not installed")
def test_this_runtime_gives_a_complete_library_scan(monkeypatch):
    # Every library ldd reads here is listed in full, so the scan is kept.
    monkeypatch.setattr(video_downloader, "_binds", {})
    binds = video_downloader._runtime_binds()
    assert video_downloader._binds.get("kept") == binds


def test_yt_dlp_never_receives_a_refused_url(fresh_state):
    with patch.object(video_downloader, "_run") as run:
        with pytest.raises(fetch.DownloadRefusedError):
            video_downloader.extract_url("file:///etc/passwd")
    run.assert_not_called()


# --- The real sandbox, where the runtime allows it -------------------------


def _sandbox_supported() -> bool:
    if not shutil.which("bwrap"):
        return False
    try:
        return (
            subprocess.run(
                [
                    "bwrap",
                    "--unshare-user",
                    "--unshare-net",
                    "--unshare-pid",
                    "--unshare-ipc",
                    "--unshare-uts",
                    "--unshare-cgroup",
                    "--ro-bind",
                    "/",
                    "/",
                    "true",
                ],
                capture_output=True,
                timeout=10,
            ).returncode
            == 0
        )
    except (OSError, subprocess.TimeoutExpired):
        return False


sandbox = pytest.mark.skipif(
    not _sandbox_supported(),
    reason="bubblewrap or user namespaces unavailable here",
)


@sandbox
def test_the_real_sandbox_passes_its_probe(config_injector, tmpdir):
    config_injector(
        {
            "user_agent": None,
            "max_dl_filesize": 1000,
            "data_dir": str(tmpdir.mkdir("data")),
        }
    )
    assert video_downloader.probe() is True


@sandbox
def test_the_real_sandbox_is_killed_at_its_limit(monkeypatch):
    with pytest.raises(video_downloader.ExtractionError):
        video_downloader._run(
            [
                "run",
                "--",
                "/usr/bin/python3",
                "-c",
                "import time; time.sleep(30)",
            ],
            1.5,
            video_downloader._base_env(),
        )


@sandbox
@pytest.mark.skipif(
    importlib.util.find_spec("yt_dlp") is None, reason="yt-dlp not installed"
)
def test_yt_dlp_starts_in_the_real_sandbox():
    out = video_downloader._run(
        [
            "run",
            "--",
            video_downloader.PYTHON,
            "-I",
            "-m",
            "yt_dlp",
            "--version",
        ],
        30,
        video_downloader._base_env(),
    )
    assert out.strip()
