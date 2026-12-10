"""Characterization of net.download (T-006).

These tests pin behavior of the current URL download path that the redesign in
NEKO-002 must keep. They serve files from an HTTP server on the loopback
interface inside the test process, so they need no internet access. Behavior
the redesign is meant to change, such as unchecked schemes, destinations and
redirect targets or the missing time limits, is deliberately not pinned here.
"""

import http.server
import subprocess
import threading
from unittest.mock import patch

import pytest

from szurubooru import errors
from szurubooru.func import net

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
HTML = b"<!DOCTYPE html><html><body>A post page</body></html>"


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.server.requests.append(
            {"path": self.path, "headers": dict(self.headers.items())}
        )
        status, headers, body = self.server.routes.get(
            self.path, (404, {}, b"")
        )
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args) -> None:
        pass


@pytest.fixture
def http_server():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.routes = {}
    server.requests = []
    server.url = "http://127.0.0.1:%d" % server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector({"user_agent": None, "max_dl_filesize": 1000})


@pytest.fixture(autouse=True)
def no_proxy(monkeypatch):
    # A proxy configured in the environment must not intercept loopback.
    for name in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY"):
        monkeypatch.delenv(name, raising=False)


def _yt_dlp_prints(url: str):
    return subprocess.CompletedProcess(
        args=[], returncode=0, stdout=url + "\n", stderr=""
    )


def _yt_dlp_fails(*_args, **_kwargs):
    raise subprocess.CalledProcessError(1, "yt-dlp")


def test_download_returns_the_response_body(http_server):
    http_server.routes["/image.png"] = (200, {}, PNG)

    assert net.download(http_server.url + "/image.png") == PNG


def test_download_sends_configured_user_agent_and_referer(
    http_server, config_injector
):
    config_injector({"user_agent": "nekomaru-test/1", "max_dl_filesize": 1000})
    http_server.routes["/image.png"] = (200, {}, PNG)
    url = http_server.url + "/image.png"

    net.download(url)

    headers = http_server.requests[0]["headers"]
    assert headers["User-Agent"] == "nekomaru-test/1"
    assert headers["Referer"] == url


def test_download_follows_a_redirect_to_the_file(http_server):
    http_server.routes["/avatar"] = (302, {"Location": "/image.png"}, b"")
    http_server.routes["/image.png"] = (200, {}, PNG)

    assert net.download(http_server.url + "/avatar") == PNG
    assert [r["path"] for r in http_server.requests] == [
        "/avatar",
        "/image.png",
    ]


def test_download_accepts_a_file_exactly_at_the_size_limit(http_server):
    http_server.routes["/file"] = (200, {}, b"x" * 1000)

    assert len(net.download(http_server.url + "/file")) == 1000


def test_download_rejects_a_file_over_the_size_limit(http_server):
    http_server.routes["/file"] = (200, {}, b"x" * 1001)
    url = http_server.url + "/file"

    with pytest.raises(net.DownloadTooLargeError) as ex:
        net.download(url)

    assert str(ex.value) == "Download target exceeds maximum. (1000)"
    assert ex.value.extra_fields == {"URL": url}


def test_download_reports_the_http_status_of_a_failed_response(http_server):
    url = http_server.url + "/missing.png"

    with pytest.raises(net.DownloadError) as ex:
        net.download(url)

    assert str(ex.value) == "Download target returned HTTP 404. (Not Found)"
    assert ex.value.extra_fields == {"URL": url}


def test_download_without_video_downloader_never_runs_yt_dlp(http_server):
    http_server.routes["/image.png"] = (200, {}, PNG)

    with patch("szurubooru.func.net.subprocess.run") as run:
        assert net.download(http_server.url + "/image.png") == PNG
    run.assert_not_called()


def test_video_downloader_fetches_the_url_yt_dlp_prints(http_server):
    http_server.routes["/page"] = (200, {}, HTML)
    http_server.routes["/media.png"] = (200, {}, PNG)

    with patch(
        "szurubooru.func.net.subprocess.run",
        return_value=_yt_dlp_prints(http_server.url + "/media.png"),
    ) as run:
        content = net.download(
            http_server.url + "/page", use_video_downloader=True
        )

    assert content == PNG
    assert [r["path"] for r in http_server.requests] == ["/media.png"]
    command = run.call_args.args[0]
    assert command[0] == "yt-dlp"
    assert "--get-url" in command
    assert http_server.url + "/page" in command


def test_video_downloader_failure_still_returns_media_from_the_url(
    http_server,
):
    http_server.routes["/image.png"] = (200, {}, PNG)

    with patch("szurubooru.func.net.subprocess.run", _yt_dlp_fails):
        content = net.download(
            http_server.url + "/image.png", use_video_downloader=True
        )

    assert content == PNG


def test_video_downloader_failure_on_a_page_is_an_error(http_server):
    http_server.routes["/page"] = (200, {}, HTML)

    with patch("szurubooru.func.net.subprocess.run", _yt_dlp_fails):
        with pytest.raises(errors.ThirdPartyError):
            net.download(http_server.url + "/page", use_video_downloader=True)
