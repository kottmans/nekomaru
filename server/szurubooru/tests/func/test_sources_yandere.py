"""The yande.re resolver (T-014) and its visibility contract (T-019)."""

import hashlib
import json
from unittest.mock import patch

import pytest

from szurubooru.func import fetch, net, sources, video_downloader
from szurubooru.func.sources import base, limiter
from szurubooru.tests.fake_web import Route

JPG = b"\xff\xd8\xff\xe0" + b"\x02" * 64
JPG_MD5 = hashlib.md5(JPG).hexdigest()
MEDIA_PATH = "/image/%s/yande.re%%201234%%20tag.jpg" % JPG_MD5
API_PATH = "/post.json?tags=id:1234&api_version=2&include_tags=1&filter=1"


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector({"user_agent": None, "max_dl_filesize": 1000})


@pytest.fixture(autouse=True)
def quick_limiter(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(limiter, "sleep", lambda seconds: None)
    yield
    limiter.reset()


def post(**changes):
    answer = {
        "id": 1234,
        "status": "active",
        "md5": JPG_MD5,
        "file_url": "https://files.yande.re" + MEDIA_PATH,
        "sample_url": "https://files.yande.re/sample/x.jpg",
        "jpeg_url": "https://files.yande.re/jpeg/x.jpg",
        "tags": "some_artist some_circle sweater thighhighs bad_anatomy",
    }
    answer.update(changes)
    return answer


TYPES = {
    "some_artist": "artist",
    "some_circle": "circle",
    "sweater": "general",
    "bad_anatomy": "faults",
}


def serve(fake_web, posts=None, status=200, tags=None):
    body = {"posts": [post()] if posts is None else posts}
    body["tags"] = TYPES if tags is None else tags
    fake_web.routes[API_PATH] = Route(status, {}, json.dumps(body).encode())
    fake_web.routes[MEDIA_PATH] = Route(body=JPG)


def paths(fake_web):
    return [request["path"] for request in fake_web.requests]


@pytest.mark.parametrize(
    "url",
    [
        "https://yande.re/post/show/1234",
        "https://yande.re/post/show/1234/",
        "https://yande.re/post/show/1234/some_artist-sweater",
        "http://yande.re/post/show/1234?tags=x#y",
    ],
)
def test_recognized_post_urls(url):
    recognized = sources.recognize(url)

    assert recognized.site == "yandere"
    assert recognized.post_id == 1234
    assert recognized.page_url == "https://yande.re/post/show/1234"


@pytest.mark.parametrize(
    "url",
    [
        "https://yande.re/post",
        "https://yande.re/post?tags=sweater",
        "https://files.yande.re/image/x.jpg",
        "https://www.yande.re/post/show/1234",
        "https://yande.re.evil.test/post/show/1234",
        "https://yande.re:8443/post/show/1234",
    ],
)
def test_other_urls_are_not_recognized(url):
    assert sources.recognize(url) is None


@pytest.mark.parametrize(
    "path",
    [
        "/post/show/abc",
        "/post/show/0",
        "/post/show/01234",
        "/post/show/1234/title/extra",
        "/post/show/",
    ],
)
def test_an_invalid_id_on_the_post_route_is_an_error(fake_web, path):
    with pytest.raises(base.InvalidPostUrlError):
        net.download("https://yande.re" + path)
    assert fake_web.requests == []


def test_a_post_url_imports_the_original_file_with_typed_tags(fake_web):
    serve(fake_web)

    with patch.object(video_downloader, "extract_url") as extract:
        content = net.download(
            "https://yande.re/post/show/1234", use_video_downloader=True
        )

    assert content == JPG
    assert paths(fake_web) == [API_PATH, MEDIA_PATH]
    extract.assert_not_called()
    api, media = fake_web.requests
    assert api["headers"]["Host"] == "yande.re"
    assert media["headers"]["Host"] == "files.yande.re"
    assert media["headers"]["Referer"] == "https://yande.re/post/show/1234"
    resolved = sources.resolve(
        sources.recognize("https://yande.re/post/show/1234")
    )
    assert resolved.tags == [
        ("some_artist", "artist"),
        ("some_circle", "circle"),
        ("sweater", "general"),
        ("thighhighs", None),
        ("bad_anatomy", "faults"),
    ]


def test_the_api_request_asks_for_the_visibility_filter(fake_web):
    serve(fake_web)

    sources.resolve(sources.recognize("https://yande.re/post/show/1234"))

    assert "filter=1" in fake_web.requests[0]["path"]


def test_a_withheld_post_is_not_found_or_not_visible(fake_web):
    # With filter=1 Moebooru leaves out a post this account may not see.
    serve(fake_web, posts=[], tags={})

    with pytest.raises(base.PostNotFoundError) as ex:
        net.download("https://yande.re/post/show/1234")
    assert "not visible" in str(ex.value)
    assert paths(fake_web) == [API_PATH]


@pytest.mark.parametrize(
    "posts,status,error",
    [
        ([post(status="deleted")], 200, base.PostDeletedError),
        ([post(file_url=None)], 200, base.PostRestrictedError),
        ([post(file_url="")], 200, base.PostRestrictedError),
        ([post(id=999)], 200, base.SiteAnswerError),
        ([], 403, base.SiteRefusedError),
        ([], 500, base.SiteAnswerError),
    ],
)
def test_each_failure_has_its_own_error(fake_web, posts, status, error):
    serve(fake_web, posts=posts, status=status)

    with pytest.raises(error):
        net.download("https://yande.re/post/show/1234")
    assert MEDIA_PATH not in paths(fake_web)
    assert "/sample/x.jpg" not in paths(fake_web)
    assert "/jpeg/x.jpg" not in paths(fake_web)


def test_a_malformed_answer_is_an_error(fake_web):
    fake_web.routes[API_PATH] = Route(body=b"[1, 2]")

    with pytest.raises(base.SiteAnswerError):
        net.download("https://yande.re/post/show/1234")


def test_an_api_redirect_is_an_error(fake_web):
    fake_web.routes[API_PATH] = Route(302, {"Location": "/elsewhere"})

    with pytest.raises(base.SiteAnswerError):
        net.download("https://yande.re/post/show/1234")


def test_a_checksum_mismatch_is_refused(fake_web):
    serve(fake_web, posts=[post(md5="f" * 32)])

    with pytest.raises(base.ChecksumMismatchError):
        net.download("https://yande.re/post/show/1234")


def test_rate_limiting_starts_the_shared_cooldown(fake_web):
    fake_web.routes[API_PATH] = Route(429, {"Retry-After": "20"}, b"{}")

    with pytest.raises(base.SiteRateLimitedError):
        net.download("https://yande.re/post/show/1234")
    with pytest.raises(base.SiteRateLimitedError):
        net.download("https://yande.re/post/show/1234")
    assert paths(fake_web) == [API_PATH]


def test_yandere_keeps_its_own_interval(monkeypatch, fake_web):
    reserved = []
    monkeypatch.setattr(
        limiter,
        "reserve",
        lambda site, interval: reserved.append((site, interval)),
    )
    serve(fake_web)

    net.download("https://yande.re/post/show/1234")

    assert reserved == [("yandere", 1.0)]
