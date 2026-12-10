"""The yt-dlp sandbox and its proxy (T-008, SEC-001 as amended)."""

import json
import shutil
import socket
import subprocess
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


def test_proxy_limits_the_bytes_of_a_tunnel(proxy, fake_web):
    big = b"x" * (proxy.byte_limit + 500_000)
    fake_web.routes["/big"] = Route(body=big)

    answer = _ask(
        proxy,
        b"CONNECT media.test:80 HTTP/1.1\r\n\r\n"
        b"GET /big HTTP/1.1\r\nHost: media.test\r\n\r\n",
    )

    assert len(answer) < len(big)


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
                ["bwrap", "--unshare-all", "--ro-bind", "/", "/", "true"],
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
