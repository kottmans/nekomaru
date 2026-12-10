"""The Gelbooru (T-015) and Zerochan (T-016) resolvers, offline."""

import hashlib
import json
import logging
import urllib.parse

import pytest

from szurubooru.func import fetch, net, sources
from szurubooru.func.sources import base, gelbooru, limiter
from szurubooru.tests.fake_web import Route

IMG = b"\x89PNG\r\n\x1a\n" + b"\x03" * 64
IMG_MD5 = hashlib.md5(IMG).hexdigest()
USER_ID = "synthetic-user-marker"
API_KEY = "synthetic-key-marker"
USERNAME = "synthetic-name-marker"


@pytest.fixture(autouse=True)
def quick_limiter(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(limiter, "sleep", lambda seconds: None)
    yield
    limiter.reset()


@pytest.fixture
def configured(config_injector):
    config_injector(
        {
            "user_agent": None,
            "max_dl_filesize": 1000,
            "url_import": {
                "sites": {
                    "gelbooru": {"user_id": USER_ID, "api_key": API_KEY},
                    "zerochan": {"username": USERNAME},
                }
            },
        }
    )


@pytest.fixture
def unconfigured(config_injector):
    config_injector({"user_agent": None, "max_dl_filesize": 1000})


def paths(fake_web):
    return [request["path"] for request in fake_web.requests]


def secrets_absent(*texts):
    for text in texts:
        for marker in (USER_ID, API_KEY, USERNAME):
            assert marker not in text


# --- Gelbooru --------------------------------------------------------------


def gelbooru_path(**params):
    url = gelbooru._api_url(params, {"user_id": USER_ID, "api_key": API_KEY})
    parts = urllib.parse.urlsplit(url)
    return parts.path + "?" + parts.query


POST_PATH = gelbooru_path(page="dapi", s="post", q="index", json="1", id="77")
MEDIA = "/images/ab/cd/%s.png" % IMG_MD5


def tag_path(names):
    return gelbooru_path(
        page="dapi",
        s="tag",
        q="index",
        json="1",
        limit="100",
        names=" ".join(names),
    )


def gelbooru_post(**changes):
    post = {
        "id": 77,
        "md5": IMG_MD5,
        "file_url": "https://img3.gelbooru.com" + MEDIA,
        "tags": "some_artist some_series 1girl highres",
    }
    post.update(changes)
    return post


def serve_gelbooru(fake_web, posts=None, tags=None, status=200):
    body = {"@attributes": {"count": 1}, "post": posts or [gelbooru_post()]}
    fake_web.routes[POST_PATH] = Route(status, {}, json.dumps(body).encode())
    fake_web.routes[MEDIA] = Route(body=IMG)
    names = ["some_artist", "some_series", "1girl", "highres"]
    answer = {
        "tag": tags
        if tags is not None
        else [
            {"name": "some_artist", "type": 1},
            {"name": "some_series", "type": 3},
            {"name": "1girl", "type": 0},
            {"name": "highres", "type": 5},
        ]
    }
    fake_web.routes[tag_path(names)] = Route(body=json.dumps(answer).encode())


GELBOORU_URL = "https://gelbooru.com/index.php?page=post&s=view&id=77&tags=x"


@pytest.mark.parametrize(
    "url,recognized",
    [
        (GELBOORU_URL, True),
        ("https://gelbooru.com/index.php?id=77&s=view&page=post", True),
        ("https://gelbooru.com/index.php?page=post&s=list&tags=x", False),
        ("https://gelbooru.com/", False),
        ("https://img3.gelbooru.com/images/x.png", False),
        (
            "https://gelbooru.com.evil.test/index.php?page=post&s=view&id=1",
            False,
        ),
    ],
)
def test_gelbooru_recognition(unconfigured, url, recognized):
    result = sources.recognize(url)
    assert (result is not None) == recognized
    if result:
        assert result.page_url == (
            "https://gelbooru.com/index.php?page=post&s=view&id=77"
        )


@pytest.mark.parametrize(
    "query",
    [
        "page=post&s=view",
        "page=post&s=view&id=abc",
        "page=post&s=view&id=0",
        "page=post&s=view&id=1&id=2",
        "page=post&page=post&s=view&id=1",
    ],
)
def test_gelbooru_invalid_post_urls(unconfigured, fake_web, query):
    with pytest.raises(base.InvalidPostUrlError):
        net.download("https://gelbooru.com/index.php?" + query)
    assert fake_web.requests == []


def test_gelbooru_without_a_key_is_refused_before_any_request(
    unconfigured, fake_web
):
    with pytest.raises(base.SiteNotConfiguredError):
        net.download(GELBOORU_URL)
    assert fake_web.requests == []
    assert "gelbooru" not in sources.usable_sites()


def test_gelbooru_imports_the_file_with_typed_tags(configured, fake_web):
    serve_gelbooru(fake_web)

    content = net.download(GELBOORU_URL)
    resolved = sources.resolve(sources.recognize(GELBOORU_URL))

    assert content == IMG
    assert resolved.tags == [
        ("some_artist", "artist"),
        ("some_series", "copyright"),
        ("1girl", "general"),
        ("highres", "meta"),
    ]
    assert resolved.types_complete is True
    media = [r for r in fake_web.requests if r["path"] == MEDIA][0]
    secrets_absent(media["path"], json.dumps(media["headers"]))
    assert "gelbooru" in sources.usable_sites()


def test_gelbooru_tag_types_come_in_bounded_batches(configured, fake_web):
    names = ["tag_%03d" % i for i in range(150)]
    serve_gelbooru(fake_web, posts=[gelbooru_post(tags=" ".join(names))])
    first, second = names[:100], names[100:]
    for batch in (first, second):
        fake_web.routes[tag_path(batch)] = Route(
            body=json.dumps(
                {"tag": [{"name": n, "type": 0} for n in batch]}
            ).encode()
        )

    resolved = sources.resolve(sources.recognize(GELBOORU_URL))

    assert all(tag_type == "general" for _, tag_type in resolved.tags)
    assert resolved.types_complete is True
    assert tag_path(first) in paths(fake_web)
    assert tag_path(second) in paths(fake_web)


def test_a_partial_type_lookup_imports_the_rest_and_says_so(
    configured, fake_web
):
    serve_gelbooru(fake_web, tags=[{"name": "some_artist", "type": 1}])

    resolved = sources.resolve(sources.recognize(GELBOORU_URL))

    assert resolved.tags[0] == ("some_artist", "artist")
    assert resolved.tags[1] == ("some_series", None)
    assert resolved.types_complete is False


def test_a_failed_type_lookup_imports_names_without_types(
    configured, fake_web
):
    serve_gelbooru(fake_web)
    del fake_web.routes[
        tag_path(["some_artist", "some_series", "1girl", "highres"])
    ]

    resolved = sources.resolve(sources.recognize(GELBOORU_URL))

    assert all(tag_type is None for _, tag_type in resolved.tags)
    assert resolved.types_complete is False


@pytest.mark.parametrize(
    "body,status,error",
    [
        ({"@attributes": {"count": 0}}, 200, base.PostNotFoundError),
        (
            {"post": [gelbooru_post(file_url="")]},
            200,
            base.PostRestrictedError,
        ),
        ({"post": [gelbooru_post(id=78)]}, 200, base.SiteAnswerError),
        ({}, 401, base.SiteRefusedError),
        ({}, 500, base.SiteAnswerError),
    ],
)
def test_gelbooru_failures(configured, fake_web, caplog, body, status, error):
    fake_web.routes[POST_PATH] = Route(status, {}, json.dumps(body).encode())

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(error) as ex:
            net.download(GELBOORU_URL)
    secrets_absent(str(ex.value), caplog.text)


def test_gelbooru_checksum_mismatch(configured, fake_web):
    serve_gelbooru(fake_web, posts=[gelbooru_post(md5="0" * 32)])

    with pytest.raises(base.ChecksumMismatchError):
        net.download(GELBOORU_URL)


# --- Zerochan --------------------------------------------------------------


def zerochan_entry(**changes):
    entry = {
        "id": 3793685,
        "full": "https://static.zerochan.net/Some.Name.full.3793685.png",
        "hash": IMG_MD5,
        "tags": ["Blue Hair", "Long Hair", "Some Name"],
    }
    entry.update(changes)
    return entry


def serve_zerochan(fake_web, entry=None, status=200):
    fake_web.routes["/3793685?json"] = Route(
        status, {}, json.dumps(entry or zerochan_entry()).encode()
    )
    fake_web.routes["/Some.Name.full.3793685.png"] = Route(body=IMG)


@pytest.mark.parametrize(
    "url,recognized",
    [
        ("https://www.zerochan.net/3793685", True),
        ("https://zerochan.net/3793685", True),
        ("https://www.zerochan.net/3793685/", True),
        ("https://www.zerochan.net/3793685#comments", True),
        ("https://www.zerochan.net/Blue+Hair", False),
        ("https://www.zerochan.net/", False),
        ("https://static.zerochan.net/x.full.1.jpg", False),
    ],
)
def test_zerochan_recognition(unconfigured, url, recognized):
    result = sources.recognize(url)
    assert (result is not None) == recognized
    if result:
        assert result.page_url == "https://www.zerochan.net/3793685"


@pytest.mark.parametrize("path", ["/03793685", "/1234567890123"])
def test_zerochan_invalid_ids(unconfigured, fake_web, path):
    with pytest.raises(base.InvalidPostUrlError):
        net.download("https://www.zerochan.net" + path)


def test_zerochan_without_a_username_is_refused(unconfigured, fake_web):
    with pytest.raises(base.SiteNotConfiguredError):
        net.download("https://www.zerochan.net/3793685")
    assert fake_web.requests == []
    assert "zerochan" not in sources.usable_sites()


def test_zerochan_imports_the_file_with_untyped_tags(configured, fake_web):
    serve_zerochan(fake_web)

    content = net.download("https://zerochan.net/3793685")
    resolved = sources.resolve(
        sources.recognize("https://zerochan.net/3793685")
    )

    assert content == IMG
    assert resolved.tags == [
        ("Blue Hair", None),
        ("Long Hair", None),
        ("Some Name", None),
    ]
    api = fake_web.requests[0]
    assert api["headers"]["Host"] == "www.zerochan.net"
    assert api["headers"]["User-Agent"] == "Nekomaru - " + USERNAME
    media = [r for r in fake_web.requests if r["path"].endswith(".png")][0]
    assert USERNAME not in media["headers"]["User-Agent"]


@pytest.mark.parametrize(
    "entry,status,error",
    [
        ({}, 404, base.PostNotFoundError),
        (zerochan_entry(full=""), 200, base.PostRestrictedError),
        (zerochan_entry(id=1), 200, base.SiteAnswerError),
        ({}, 403, base.SiteRefusedError),
    ],
)
def test_zerochan_failures(configured, fake_web, caplog, entry, status, error):
    serve_zerochan(fake_web, entry, status)

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(error) as ex:
            net.download("https://www.zerochan.net/3793685")
    secrets_absent(str(ex.value), caplog.text)


def test_zerochan_hash_is_checked(configured, fake_web):
    serve_zerochan(fake_web, zerochan_entry(hash="0" * 32))

    with pytest.raises(base.ChecksumMismatchError):
        net.download("https://www.zerochan.net/3793685")


def test_zerochan_rate_limit_starts_the_cooldown(configured, fake_web):
    fake_web.routes["/3793685?json"] = Route(429, {"Retry-After": "60"}, b"{}")

    for _ in range(2):
        with pytest.raises(base.SiteRateLimitedError):
            net.download("https://www.zerochan.net/3793685")
    assert paths(fake_web) == ["/3793685?json"]
