"""The Konachan resolver (T-031): Moebooru on konachan.com and konachan.net."""

import hashlib
import json
from unittest.mock import patch

import pytest

from szurubooru.func import net, sources, video_downloader
from szurubooru.func.sources import base, konachan, limiter, yandere
from szurubooru.tests.fake_web import Route

JPG = b"\xff\xd8\xff\xe0" + b"\x03" * 64
JPG_MD5 = hashlib.md5(JPG).hexdigest()
MEDIA_PATH = "/image/%s/Konachan.com%%20-%%20411%%20tag.jpg" % JPG_MD5
API_PATH = "/post.json?tags=id:411&api_version=2&include_tags=1&filter=1"


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector({"user_agent": None, "max_dl_filesize": 1000})


@pytest.fixture(autouse=True)
def quick_limiter(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(limiter, "sleep", lambda seconds: None)
    yield
    limiter.reset()


def post(host="konachan.com", **changes):
    answer = {
        "id": 411,
        "status": "active",
        "md5": JPG_MD5,
        "file_url": "https://%s%s" % (host, MEDIA_PATH),
        "sample_url": "https://%s/sample/x.jpg" % host,
        "jpeg_url": "https://%s/jpeg/x.jpg" % host,
        "tags": "some_artist nagato_yuki school_uniform white",
        "rating": "s",
    }
    answer.update(changes)
    return answer


TYPES = {
    "some_artist": "artist",
    "nagato_yuki": "character",
    "school_uniform": "general",
}


def serve(fake_web, posts=None, status=200, tags=None, body=None):
    if body is None:
        answer = {"posts": [post()] if posts is None else posts}
        answer["tags"] = TYPES if tags is None else tags
        body = json.dumps(answer).encode()
    fake_web.routes[API_PATH] = Route(status, {}, body)
    fake_web.routes[MEDIA_PATH] = Route(body=JPG)


def paths(fake_web):
    return [request["path"] for request in fake_web.requests]


def hosts(fake_web):
    return [request["headers"]["Host"] for request in fake_web.requests]


@pytest.mark.parametrize(
    "url,origin",
    [
        ("https://konachan.com/post/show/411", "https://konachan.com"),
        ("https://konachan.com/post/show/411/", "https://konachan.com"),
        (
            "https://konachan.com/post/show/411/nagato_yuki-white",
            "https://konachan.com",
        ),
        ("http://konachan.com/post/show/411?tags=x#y", "https://konachan.com"),
        ("https://www.konachan.com/post/show/411", "https://konachan.com"),
        ("https://konachan.net/post/show/411", "https://konachan.net"),
        ("https://www.konachan.net/post/show/411", "https://konachan.net"),
        ("https://KONACHAN.NET/post/show/411", "https://konachan.net"),
    ],
)
def test_recognized_post_urls(url, origin):
    recognized = sources.recognize(url)

    assert recognized.site == "konachan"
    assert recognized.site_name == "Konachan"
    assert recognized.post_id == 411
    assert recognized.origin == origin
    assert recognized.page_url == origin + "/post/show/411"


@pytest.mark.parametrize(
    "url",
    [
        "https://konachan.com/post",
        "https://konachan.com/post?tags=nagato_yuki",
        "https://konachan.com/image/abc/Konachan.com%20-%20411.jpg",
        "https://konachan.com.evil.test/post/show/411",
        "https://notkonachan.com/post/show/411",
        "https://konachan.org/post/show/411",
        "https://konachan.com:8443/post/show/411",
        "https://cdn.konachan.com/post/show/411",
    ],
)
def test_other_urls_are_not_recognized(url):
    assert sources.recognize(url) is None


@pytest.mark.parametrize(
    "path",
    [
        "/post/show/abc",
        "/post/show/0",
        "/post/show/0411",
        "/post/show/411/title/extra",
        "/post/show/",
    ],
)
def test_an_invalid_id_on_the_post_route_is_an_error(fake_web, path):
    with pytest.raises(base.InvalidPostUrlError) as ex:
        net.download("https://konachan.com" + path)
    assert "Konachan" in str(ex.value)
    assert fake_web.requests == []


def test_a_post_url_imports_the_original_file_with_typed_tags(fake_web):
    serve(fake_web)

    with patch.object(video_downloader, "extract_url") as extract:
        content = net.download(
            "https://konachan.com/post/show/411/nagato_yuki",
            use_video_downloader=True,
        )

    assert content == JPG
    assert paths(fake_web) == [API_PATH, MEDIA_PATH]
    assert hosts(fake_web) == ["konachan.com", "konachan.com"]
    extract.assert_not_called()
    assert fake_web.requests[1]["headers"]["Referer"] == (
        "https://konachan.com/post/show/411"
    )
    resolved = sources.resolve(
        sources.recognize("https://konachan.com/post/show/411")
    )
    assert resolved.tags == [
        ("some_artist", "artist"),
        ("nagato_yuki", "character"),
        ("school_uniform", "general"),
        ("white", None),
    ]


@pytest.mark.parametrize(
    "url",
    [
        "https://konachan.net/post/show/411",
        "https://www.konachan.net/post/show/411",
    ],
)
def test_a_konachan_net_link_is_asked_at_konachan_net(fake_web, url):
    # konachan.net's API applies its safe mode, so the link's own host is
    # asked, never konachan.com.
    serve(fake_web, posts=[post(host="konachan.net")])

    assert net.download(url) == JPG

    assert hosts(fake_web) == ["konachan.net", "konachan.net"]
    assert fake_web.requests[1]["headers"]["Referer"] == (
        "https://konachan.net/post/show/411"
    )


def test_a_post_konachan_net_does_not_show_is_not_found(fake_web):
    # konachan.net answers an empty list for a post not rated safe.
    serve(fake_web, posts=[], tags={})

    with pytest.raises(base.PostNotFoundError) as ex:
        net.download("https://konachan.net/post/show/411")
    assert str(ex.value) == (
        "Konachan post 411 was not found or is not visible to this instance."
    )
    assert paths(fake_web) == [API_PATH]
    assert hosts(fake_web) == ["konachan.net"]


def test_the_api_request_asks_for_the_visibility_filter(fake_web):
    serve(fake_web)

    sources.resolve(sources.recognize("https://konachan.com/post/show/411"))

    assert "filter=1" in fake_web.requests[0]["path"]
    assert fake_web.requests[0]["headers"]["Accept"] == "application/json"


@pytest.mark.parametrize(
    "posts,status,error",
    [
        ([post(status="deleted")], 200, base.PostDeletedError),
        ([post(file_url=None)], 200, base.PostRestrictedError),
        ([post(file_url="")], 200, base.PostRestrictedError),
        ([post(id=999)], 200, base.SiteAnswerError),
        (["not a post"], 200, base.SiteAnswerError),
        ([], 404, base.PostNotFoundError),
        ([], 401, base.SiteRefusedError),
        ([], 403, base.SiteRefusedError),
        ([], 500, base.SiteAnswerError),
    ],
)
def test_each_failure_has_its_own_error(fake_web, posts, status, error):
    serve(fake_web, posts=posts, status=status)

    with pytest.raises(error) as ex:
        net.download("https://konachan.com/post/show/411")
    assert "Konachan" in str(ex.value)
    assert MEDIA_PATH not in paths(fake_web)
    assert "/sample/x.jpg" not in paths(fake_web)
    assert "/jpeg/x.jpg" not in paths(fake_web)


@pytest.mark.parametrize(
    "body",
    [b"[1, 2]", b"{}", b'{"posts": {}}', b"not json", b"\xff\xfe"],
)
def test_a_malformed_answer_is_an_error(fake_web, body):
    serve(fake_web, body=body)

    with pytest.raises(base.SiteAnswerError):
        net.download("https://konachan.com/post/show/411")
    assert paths(fake_web) == [API_PATH]


def test_an_oversized_answer_is_an_error(fake_web):
    serve(fake_web, body=b" " * (2 * 1024 * 1024 + 1))

    with pytest.raises(base.SiteAnswerError):
        net.download("https://konachan.com/post/show/411")
    assert paths(fake_web) == [API_PATH]


def test_an_api_redirect_is_not_followed(fake_web):
    fake_web.routes[API_PATH] = Route(
        302, {"Location": "https://yande.re/post.json"}
    )

    with pytest.raises(base.SiteAnswerError):
        net.download("https://konachan.com/post/show/411")
    assert paths(fake_web) == [API_PATH]


def test_a_checksum_mismatch_is_refused(fake_web):
    serve(fake_web, posts=[post(md5="f" * 32)])

    with pytest.raises(base.ChecksumMismatchError):
        net.download("https://konachan.com/post/show/411")


def test_a_malformed_checksum_is_not_used(fake_web):
    serve(fake_web, posts=[post(md5="not-an-md5")])

    assert net.download("https://konachan.com/post/show/411") == JPG


def test_rate_limiting_cools_down_both_hosts(fake_web):
    fake_web.routes[API_PATH] = Route(429, {"Retry-After": "20"}, b"{}")

    with pytest.raises(base.SiteRateLimitedError) as ex:
        net.download("https://konachan.com/post/show/411")
    assert "Konachan" in str(ex.value)
    with pytest.raises(base.SiteRateLimitedError):
        net.download("https://konachan.net/post/show/411")
    assert paths(fake_web) == [API_PATH]


def test_konachan_and_yandere_keep_separate_limiter_keys(
    monkeypatch, fake_web
):
    reserved = []
    monkeypatch.setattr(
        limiter,
        "reserve",
        lambda site, interval: reserved.append((site, interval)),
    )
    serve(fake_web)

    net.download("https://konachan.com/post/show/411")
    serve(fake_web, posts=[post(host="konachan.net")])
    net.download("https://konachan.net/post/show/411")

    assert reserved == [("konachan", 1.0), ("konachan", 1.0)]
    assert konachan.SITE != yandere.SITE


def test_konachan_is_an_import_site():
    assert "konachan" in sources.usable_sites()
    assert sources.site_name_for_host("konachan.net") == "Konachan"
