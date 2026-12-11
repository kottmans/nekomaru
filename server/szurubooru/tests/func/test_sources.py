"""Site resolvers and the Danbooru resolver (T-009, ARC-001)."""

import base64
import hashlib
import json
import logging
import threading
import time
from unittest.mock import patch

import pytest

from szurubooru.func import fetch, net, sources, video_downloader
from szurubooru.func.sources import base, limiter
from szurubooru.tests.fake_web import Route

PNG = b"\x89PNG\r\n\x1a\n" + b"\x01" * 64
PNG_MD5 = hashlib.md5(PNG).hexdigest()
MEDIA_PATH = "/original/ab/cd/%s.png" % PNG_MD5
LOGIN = "synthetic-login-marker"
API_KEY = "synthetic-key-marker"


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector({"user_agent": None, "max_dl_filesize": 1000})


@pytest.fixture(autouse=True)
def quick_limiter(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(limiter, "sleep", lambda seconds: None)
    yield
    limiter.reset()


def post(post_id=123, **changes):
    answer = {
        "id": post_id,
        "md5": PNG_MD5,
        "file_url": "https://cdn.donmai.us" + MEDIA_PATH,
        "large_file_url": "https://cdn.donmai.us/sample/large.jpg",
        "preview_file_url": "https://cdn.donmai.us/preview.jpg",
        "is_deleted": False,
        "is_banned": False,
        "tag_string_general": "1girl solo",
        "tag_string_artist": "some_artist",
        "tag_string_copyright": "some_series",
        "tag_string_character": "some_character",
        "tag_string_meta": "highres",
    }
    answer.update(changes)
    return answer


def serve(fake_web, answer=None, status=200, post_id=123, headers=None):
    body = json.dumps(answer if answer is not None else post(post_id))
    fake_web.routes["/posts/%d.json" % post_id] = Route(
        status, headers or {}, body.encode()
    )
    fake_web.routes[MEDIA_PATH] = Route(body=PNG)


def paths(fake_web):
    return [request["path"] for request in fake_web.requests]


# --- Recognition -----------------------------------------------------------


@pytest.mark.parametrize(
    "url,origin,post_id",
    [
        ("https://danbooru.donmai.us/posts/123", "https://danbooru", 123),
        ("https://danbooru.donmai.us/posts/123/", "https://danbooru", 123),
        (
            "https://danbooru.donmai.us/posts/123?q=a+b",
            "https://danbooru",
            123,
        ),
        ("https://danbooru.donmai.us/posts/123#c", "https://danbooru", 123),
        ("http://danbooru.donmai.us/posts/123", "https://danbooru", 123),
        ("https://DANBOORU.donmai.us/posts/7", "https://danbooru", 7),
        (
            "https://danbooru.donmai.us/posts/999999999999",
            "https://danbooru",
            999999999999,
        ),
    ],
)
def test_recognized_post_urls(url, origin, post_id):
    recognized = sources.recognize(url)

    assert recognized.site == "danbooru"
    assert recognized.origin == origin + ".donmai.us"
    assert recognized.post_id == post_id
    assert recognized.page_url == "%s.donmai.us/posts/%d" % (origin, post_id)


@pytest.mark.parametrize(
    "url,page_url",
    [
        (
            "https://safebooru.donmai.us/posts/99",
            "https://safebooru.donmai.us/posts/99",
        ),
        (
            "http://safebooru.donmai.us/posts/99/?q=x",
            "https://safebooru.donmai.us/posts/99",
        ),
        ("https://donmai.moe/posts/99", "https://donmai.moe/posts/99"),
        ("https://DONMAI.moe/posts/99#c", "https://donmai.moe/posts/99"),
    ],
)
def test_safebooru_urls_are_asked_at_danbooru(url, page_url):
    recognized = sources.recognize(url)

    assert recognized.site == "danbooru"
    assert recognized.site_name == "Safebooru"
    assert recognized.origin == "https://danbooru.donmai.us"
    assert recognized.post_id == 99
    assert recognized.page_url == page_url


@pytest.mark.parametrize(
    "url",
    [
        "https://danbooru.donmai.us.evil.test/posts/1",
        "https://sub.danbooru.donmai.us/posts/1",
        "https://donmai.us/posts/1",
        "https://cdn.donmai.us/original/ab/cd/x.png",
        "https://danbooru.donmai.us/posts",
        "https://danbooru.donmai.us/posts?tags=solo",
        "https://danbooru.donmai.us/",
        "https://danbooru.donmai.us:8443/posts/1",
        "https://danbooru.donmai.us:443/posts/1",
        "https://media.test/posts/1",
        "https://donmai.moe.evil.test/posts/1",
        "https://www.donmai.moe/posts/1",
        "https://safebooru.donmai.us:8443/posts/1",
        "https://safebooru.org/index.php?page=post&s=view&id=1",
    ],
)
def test_other_urls_are_not_recognized(url):
    assert sources.recognize(url) is None


@pytest.mark.parametrize(
    "path",
    [
        "/posts/abc",
        "/posts/0",
        "/posts/0123",
        "/posts/1234567890123",
        "/posts/123/edit",
        "/posts/",
        "/posts/123.json",
        "/posts/１２３",
        "/posts/-1",
    ],
)
def test_an_invalid_id_on_the_post_route_is_an_error(fake_web, path):
    with pytest.raises(base.InvalidPostUrlError):
        net.download("https://danbooru.donmai.us" + path)
    assert fake_web.requests == []


def test_the_url_rules_apply_before_recognition():
    with pytest.raises(fetch.DownloadRefusedError):
        sources.recognize("https://user:pw@danbooru.donmai.us/posts/1")


# --- Resolution ------------------------------------------------------------


def test_a_post_url_imports_the_original_file(fake_web):
    serve(fake_web)

    content = net.download("https://danbooru.donmai.us/posts/123?q=solo")

    assert content == PNG
    assert paths(fake_web) == ["/posts/123.json", MEDIA_PATH]
    api, media = fake_web.requests
    assert api["headers"]["Host"] == "danbooru.donmai.us"
    assert api["headers"]["Accept"] == "application/json"
    assert media["headers"]["Host"] == "cdn.donmai.us"
    assert media["headers"]["Referer"] == (
        "https://danbooru.donmai.us/posts/123"
    )
    assert "Authorization" not in api["headers"]


@pytest.mark.parametrize(
    "url",
    ["https://safebooru.donmai.us/posts/123", "https://donmai.moe/posts/123"],
)
def test_a_safebooru_post_rated_general_imports_through_danbooru(
    fake_web, url
):
    serve(fake_web, post(rating="g"))

    content = net.download(url)

    assert content == PNG
    assert paths(fake_web) == ["/posts/123.json", MEDIA_PATH]
    assert fake_web.requests[0]["headers"]["Host"] == "danbooru.donmai.us"
    resolved = sources.resolve(sources.recognize(url))
    assert resolved.page_url == url
    assert resolved.site_name == "Safebooru"


@pytest.mark.parametrize("rating", ["s", "q", "e", None, "G", ""])
def test_a_post_safebooru_hides_is_refused(fake_web, rating):
    serve(fake_web, post(rating=rating))

    with pytest.raises(base.PostNotShownError) as ex:
        net.download("https://safebooru.donmai.us/posts/123")

    assert str(ex.value) == (
        "Safebooru does not show post 123; it shows only posts rated general."
    )
    assert paths(fake_web) == ["/posts/123.json"]


@pytest.mark.parametrize("rating", ["g", "s", "q", "e"])
def test_danbooru_links_ignore_the_rating(fake_web, rating):
    serve(fake_web, post(rating=rating))

    assert net.download("https://danbooru.donmai.us/posts/123") == PNG


def test_a_missing_safebooru_post_is_reported_as_missing(fake_web):
    serve(fake_web, {"success": False}, 404)

    with pytest.raises(base.PostNotFoundError) as ex:
        net.download("https://safebooru.donmai.us/posts/123")
    assert str(ex.value) == "Safebooru post 123 was not found."


def test_errors_name_safebooru_for_its_links(fake_web):
    serve(fake_web, {"success": False}, 403)

    with pytest.raises(base.SiteRefusedError) as ex:
        net.download("https://safebooru.donmai.us/posts/123")
    assert str(ex.value).startswith("Safebooru refused")
    assert fake_web.requests[0]["headers"]["Host"] == "danbooru.donmai.us"


def test_resolution_reports_the_tags_with_their_types(fake_web):
    serve(fake_web)

    resolved = sources.resolve(
        sources.recognize("https://danbooru.donmai.us/posts/123")
    )

    assert resolved.tags == [
        ("1girl", "general"),
        ("solo", "general"),
        ("some_artist", "artist"),
        ("some_series", "copyright"),
        ("some_character", "character"),
        ("highres", "meta"),
    ]
    assert paths(fake_web) == ["/posts/123.json"]


def test_a_post_url_never_reaches_yt_dlp_or_a_page_fetch(fake_web):
    serve(fake_web)

    with patch.object(video_downloader, "extract_url") as extract:
        content = net.download(
            "https://danbooru.donmai.us/posts/123", use_video_downloader=True
        )

    assert content == PNG
    extract.assert_not_called()
    assert "/posts/123" not in paths(fake_web)


@pytest.mark.parametrize(
    "answer,status,error",
    [
        ({"success": False}, 404, base.PostNotFoundError),
        (post(is_deleted=True), 200, base.PostDeletedError),
        (post(is_banned=True), 200, base.PostRestrictedError),
        (post(file_url=None), 200, base.PostRestrictedError),
        (
            {k: v for k, v in post().items() if k != "file_url"},
            200,
            base.PostRestrictedError,
        ),
        (post(file_url=""), 200, base.PostRestrictedError),
        ({"success": False}, 401, base.SiteRefusedError),
        ({"success": False}, 403, base.SiteRefusedError),
        ({"success": False}, 500, base.SiteAnswerError),
        (post(id=124), 200, base.SiteAnswerError),
        (["not", "a", "post"], 200, base.SiteAnswerError),
    ],
)
def test_each_failure_has_its_own_error(fake_web, answer, status, error):
    serve(fake_web, answer, status)

    with pytest.raises(error):
        net.download("https://danbooru.donmai.us/posts/123")
    assert MEDIA_PATH not in paths(fake_web)
    assert "/sample/large.jpg" not in paths(fake_web)


def test_a_malformed_answer_is_an_error(fake_web):
    fake_web.routes["/posts/123.json"] = Route(body=b"<html>oops</html>")

    with pytest.raises(base.SiteAnswerError):
        net.download("https://danbooru.donmai.us/posts/123")


def test_an_api_redirect_is_an_error(fake_web):
    fake_web.routes["/posts/123.json"] = Route(
        302, {"Location": "https://cdn.donmai.us" + MEDIA_PATH}
    )
    fake_web.routes[MEDIA_PATH] = Route(body=PNG)

    with pytest.raises(base.SiteAnswerError):
        net.download("https://danbooru.donmai.us/posts/123")
    assert paths(fake_web) == ["/posts/123.json"]


def test_a_slow_api_is_a_timeout(fake_web, monkeypatch):
    monkeypatch.setattr(fetch, "API_DEADLINE", 0.5)
    monkeypatch.setattr(fetch, "READ_GAP", 0.3)
    fake_web.routes["/posts/123.json"] = Route(
        body=b"{}", delay_before_headers=2
    )

    with pytest.raises(base.SiteTimeoutError):
        net.download("https://danbooru.donmai.us/posts/123")


def test_a_file_that_does_not_match_the_checksum_is_refused(fake_web):
    serve(fake_web, post(md5="0" * 32))

    with pytest.raises(base.ChecksumMismatchError):
        net.download("https://danbooru.donmai.us/posts/123")


def test_a_failed_media_download_is_reported_for_the_post(fake_web):
    serve(fake_web)
    fake_web.routes[MEDIA_PATH] = Route(403, body=b"no")

    with pytest.raises(base.MediaDownloadError) as ex:
        net.download("https://danbooru.donmai.us/posts/123")
    assert (
        str(ex.value)
        == "The file of Danbooru post 123 could not be downloaded."
    )


def test_an_oversized_file_is_refused(fake_web):
    serve(fake_web)
    fake_web.routes[MEDIA_PATH] = Route(body=b"x" * 2000)

    with pytest.raises(fetch.DownloadTooLargeError):
        net.download("https://danbooru.donmai.us/posts/123")


def test_rate_limiting_starts_a_shared_cooldown(fake_web):
    serve(fake_web, {"success": False}, 429, headers={"Retry-After": "30"})

    with pytest.raises(base.SiteRateLimitedError) as ex:
        net.download("https://danbooru.donmai.us/posts/123")
    assert "30 s" in str(ex.value)
    with pytest.raises(base.SiteRateLimitedError):
        net.download("https://danbooru.donmai.us/posts/123")
    assert paths(fake_web) == ["/posts/123.json"]


# --- Credentials -----------------------------------------------------------


@pytest.fixture
def credentials(config_injector):
    config_injector(
        {
            "user_agent": None,
            "max_dl_filesize": 1000,
            "url_import": {
                "sites": {"danbooru": {"login": LOGIN, "api_key": API_KEY}}
            },
        }
    )


def test_credentials_go_only_to_the_api(fake_web, credentials):
    serve(fake_web)

    net.download("https://danbooru.donmai.us/posts/123")

    api, media = fake_web.requests
    expected = base64.b64encode(("%s:%s" % (LOGIN, API_KEY)).encode())
    assert api["headers"]["Authorization"] == "Basic " + expected.decode()
    assert "Authorization" not in media["headers"]


@pytest.mark.parametrize(
    "answer,status",
    [
        ({"success": False}, 404),
        ({"success": False}, 403),
        ({"success": False}, 500),
        (post(file_url=None), 200),
        (post(md5="0" * 32), 200),
    ],
)
def test_credentials_appear_in_no_error_or_log(
    fake_web, credentials, caplog, answer, status
):
    serve(fake_web, answer, status)
    encoded = base64.b64encode(("%s:%s" % (LOGIN, API_KEY)).encode())

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(fetch.DownloadError) as ex:
            net.download("https://danbooru.donmai.us/posts/123")

    for text in (str(ex.value), repr(ex.value.extra_fields), caplog.text):
        assert LOGIN not in text
        assert API_KEY not in text
        assert encoded.decode() not in text


# --- The limiter -----------------------------------------------------------


def test_concurrent_requests_keep_the_interval(monkeypatch):
    monkeypatch.setattr(limiter, "sleep", time.sleep)
    started = []
    lock = threading.Lock()

    def worker():
        limiter.reserve("test", 0.2)
        with lock:
            started.append(time.monotonic())

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    started.sort()
    gaps = [later - earlier for earlier, later in zip(started, started[1:])]
    assert all(gap >= 0.18 for gap in gaps), gaps


def test_a_request_that_would_wait_too_long_fails_as_busy(monkeypatch):
    monkeypatch.setattr(limiter, "now", lambda: 1000.0)
    for _ in range(11):
        limiter.reserve("test", 0.5)
    with pytest.raises(limiter.Busy):
        limiter.reserve("test", 0.5)


def test_a_cooldown_stops_every_caller(monkeypatch):
    limiter.cool_down("test", 30)
    with pytest.raises(limiter.CoolingDown) as ex:
        limiter.reserve("test", 0.5)
    assert 29 < ex.value.seconds <= 30


def test_a_cooldown_stops_a_caller_that_reserved_before_it(monkeypatch):
    limiter.reserve("test", 0.5)

    def sleep_while_rate_limited(seconds):
        limiter.cool_down("test", 30)

    monkeypatch.setattr(limiter, "sleep", sleep_while_rate_limited)
    with pytest.raises(limiter.CoolingDown):
        limiter.reserve("test", 0.5)


@pytest.mark.parametrize(
    "value,seconds",
    [("30", 30), (None, 60), ("soon", 60), ("99999", 600), ("0", 1)],
)
def test_retry_after_values(value, seconds):
    assert limiter.retry_after_seconds(value) == seconds
