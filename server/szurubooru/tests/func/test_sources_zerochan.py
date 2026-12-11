"""The Zerochan resolver (T-016), offline."""

import hashlib
import json
import logging

import pytest

from szurubooru.func import net, sources
from szurubooru.func.sources import base, limiter
from szurubooru.tests.fake_web import Route

IMG = b"\x89PNG\r\n\x1a\n" + b"\x03" * 64
IMG_MD5 = hashlib.md5(IMG).hexdigest()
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
        for marker in (USERNAME,):
            assert marker not in text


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
