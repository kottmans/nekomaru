"""Characterization of net.download (T-006), carried onto the guarded fetch.

These tests pin behavior of the URL download path that the redesign keeps.
They serve files from loopback fixture servers through the guarded fetch's
injected resolver and connector (see ``szurubooru.tests.fake_web``), so they
need no internet access. T-008 and T-018 changed three expectations, as
SEC-001 requires: the Referer is the URL's origin, errors carry no URL, and a
page yt-dlp cannot extract is a DownloadError.
"""

from unittest.mock import patch

import pytest

from szurubooru.func import net, video_downloader
from szurubooru.tests.fake_web import Route

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
HTML = b"<!DOCTYPE html><html><body>A post page</body></html>"


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector({"user_agent": None, "max_dl_filesize": 1000})


def test_download_returns_the_response_body(fake_web):
    fake_web.routes["/image.png"] = Route(body=PNG)

    assert net.download(fake_web.url("/image.png")) == PNG


def test_download_sends_configured_user_agent_and_origin_referer(
    fake_web, config_injector
):
    config_injector({"user_agent": "nekomaru-test/1", "max_dl_filesize": 1000})
    fake_web.routes["/image.png?a=1"] = Route(body=PNG)

    net.download(fake_web.url("/image.png?a=1"))

    headers = fake_web.requests[0]["headers"]
    assert headers["User-Agent"] == "nekomaru-test/1"
    assert headers["Referer"] == fake_web.url("/")


def test_download_follows_a_redirect_to_the_file(fake_web):
    fake_web.routes["/avatar"] = Route(302, {"Location": "/image.png"})
    fake_web.routes["/image.png"] = Route(body=PNG)

    assert net.download(fake_web.url("/avatar")) == PNG
    assert [r["path"] for r in fake_web.requests] == ["/avatar", "/image.png"]


def test_download_accepts_a_file_exactly_at_the_size_limit(fake_web):
    fake_web.routes["/file"] = Route(body=b"x" * 1000)

    assert len(net.download(fake_web.url("/file"))) == 1000


def test_download_rejects_a_file_over_the_size_limit(fake_web):
    fake_web.routes["/file"] = Route(body=b"x" * 1001)
    url = fake_web.url("/file")

    with pytest.raises(net.DownloadTooLargeError) as ex:
        net.download(url)

    assert str(ex.value) == "Download target exceeds maximum. (1000)"
    assert not ex.value.extra_fields
    assert url not in str(ex.value)


def test_download_reports_the_http_status_of_a_failed_response(fake_web):
    # The reason phrase is the remote server's free text; this one repeats
    # the request's path and query, which the error must not carry.
    path = "/missing.png?token=synthetic-secret-marker"
    url = fake_web.url(path)
    fake_web.routes[path] = Route(404, body=b"no", reason="Not Found " + url)

    with pytest.raises(net.DownloadError) as ex:
        net.download(url)

    assert str(ex.value) == "Download target returned HTTP 404."
    assert not ex.value.extra_fields
    assert "synthetic-secret-marker" not in str(ex.value)


def test_download_without_video_downloader_never_runs_yt_dlp(fake_web):
    fake_web.routes["/image.png"] = Route(body=PNG)

    with patch.object(video_downloader, "extract_url") as extract:
        assert net.download(fake_web.url("/image.png")) == PNG
    extract.assert_not_called()


def test_video_downloader_fetches_the_url_yt_dlp_prints(fake_web):
    fake_web.routes["/page"] = Route(body=HTML)
    fake_web.routes["/media.png"] = Route(body=PNG)

    with patch.object(
        video_downloader,
        "extract_url",
        return_value=fake_web.url("/media.png"),
    ) as extract:
        content = net.download(
            fake_web.url("/page"), use_video_downloader=True
        )

    assert content == PNG
    assert [r["path"] for r in fake_web.requests] == ["/media.png"]
    extract.assert_called_once_with(fake_web.url("/page"))


def test_the_url_yt_dlp_prints_passes_the_same_checks(fake_web):
    with patch.object(
        video_downloader, "extract_url", return_value="http://127.0.0.1/x"
    ):
        with pytest.raises(net.DownloadError):
            net.download(fake_web.url("/page"), use_video_downloader=True)
    assert fake_web.requests == []


@pytest.mark.parametrize(
    "failure", [video_downloader.ExtractionError, video_downloader.Unavailable]
)
def test_video_downloader_failure_still_returns_media_from_the_url(
    fake_web, failure
):
    fake_web.routes["/image.png"] = Route(body=PNG)

    with patch.object(video_downloader, "extract_url", side_effect=failure()):
        content = net.download(
            fake_web.url("/image.png"), use_video_downloader=True
        )

    assert content == PNG


@pytest.mark.parametrize(
    "failure", [video_downloader.ExtractionError, video_downloader.Unavailable]
)
def test_video_downloader_failure_on_a_page_is_a_download_error(
    fake_web, failure
):
    fake_web.routes["/page"] = Route(body=HTML)

    with patch.object(video_downloader, "extract_url", side_effect=failure()):
        with pytest.raises(net.DownloadError) as ex:
            net.download(fake_web.url("/page"), use_video_downloader=True)
    # T-033: a page yt-dlp could not extract from is an unsupported page link.
    expected = (
        net.UnsupportedPageError
        if failure is video_downloader.ExtractionError
        else failure
    )
    assert isinstance(ex.value, expected)
