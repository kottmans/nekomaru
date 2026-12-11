"""Links the server does not import (T-033): extension-only sites, and page
links that no site resolves."""

from unittest.mock import patch

import pytest

from szurubooru.func import fetch, net, sources, video_downloader
from szurubooru.func.sources import base
from szurubooru.tests.fake_web import Route

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
HTML = b"<!DOCTYPE html><html><body>A gallery page</body></html>"


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector({"user_agent": None, "max_dl_filesize": 1000})


# --- Extension-only sites --------------------------------------------------


@pytest.mark.parametrize(
    "url,site",
    [
        ("https://gelbooru.com/index.php?page=post&s=view&id=77", "Gelbooru"),
        (
            "https://www.gelbooru.com/index.php?page=post&s=view&id=7",
            "Gelbooru",
        ),
        ("https://gelbooru.com/index.php?page=post&s=list&tags=x", "Gelbooru"),
        ("https://GELBOORU.com/", "Gelbooru"),
        ("https://www.pixiv.net/artworks/123", "Pixiv"),
        ("https://www.pixiv.net/en/artworks/123", "Pixiv"),
        ("https://pixiv.net/member_illust.php?illust_id=123", "Pixiv"),
        # The same DNS hosts, spelled with the root dot, a port or in
        # full-width letters.
        ("https://gelbooru.com./index.php?page=post&s=view&id=1", "Gelbooru"),
        ("https://WWW.PIXIV.NET./artworks/123", "Pixiv"),
        ("https://www.pixiv.net:443/artworks/123", "Pixiv"),
        ("http://pixiv.net:8080/artworks/123", "Pixiv"),
        (
            "https://\uff47\uff45\uff4c\uff42\uff4f\uff4f\uff52\uff55.com/",
            "Gelbooru",
        ),
    ],
)
def test_extension_only_page_links_are_refused_before_any_request(
    fake_web, url, site
):
    with pytest.raises(base.ExtensionOnlySiteError) as ex:
        net.download(url)

    assert fake_web.requests == []
    assert str(ex.value) == (
        "This instance does not import %s page links, because %s's terms "
        "forbid automated retrieval. Import the post with the Nekomaru "
        "Importer browser extension while viewing its page, or upload the "
        "file." % (site, site)
    )
    with pytest.raises(base.ExtensionOnlySiteError):
        sources.recognize(url)
    assert sources.page_url_for(url) is None


@pytest.mark.parametrize(
    "url",
    [
        "https://img3.gelbooru.com/images/ab/cd/x.png",
        "https://i.pximg.net/img-original/img/2026/01/01/00/00/00/1_p0.png",
        "https://gelbooru.com.evil.test/index.php?page=post&s=view&id=1",
        "https://notgelbooru.com/index.php?page=post&s=view&id=1",
        "https://sub.pixiv.net/artworks/1",
        "https://pixiv.net.evil.test/artworks/1",
    ],
)
def test_other_hosts_are_not_refused(url):
    assert sources.recognize(url) is None


def _serve_extension_only_hosts(fake_web):
    """Make the extension-only hosts reachable, so that only the policy can
    stop a request to them."""
    for host in ("www.pixiv.net", "pixiv.net", "gelbooru.com"):
        for spelling in (host, host + "."):
            fake_web.names[spelling] = list(fake_web.names["media.test"])
    fake_web.routes["/artworks/1"] = Route(
        headers={"Content-Type": "text/html"}, body=HTML
    )


def _requested_hosts(fake_web):
    return [
        request["headers"].get("Host", "").split(":")[0]
        for request in fake_web.requests
    ]


@pytest.mark.parametrize(
    "location",
    [
        "http://www.pixiv.net:%d/artworks/1",
        "http://gelbooru.com.:%d/artworks/1",
    ],
)
def test_a_redirect_to_an_extension_only_site_is_not_followed(
    fake_web, location
):
    _serve_extension_only_hosts(fake_web)
    fake_web.routes["/hop"] = Route(
        status=302, headers={"Location": location % fake_web.http_port}
    )

    with pytest.raises(base.ExtensionOnlySiteError):
        net.download(fake_web.url("/hop"))

    assert _requested_hosts(fake_web) == ["media.test"]


def test_a_url_yt_dlp_prints_on_an_extension_only_site_is_not_fetched(
    fake_web,
):
    _serve_extension_only_hosts(fake_web)
    printed = "http://www.pixiv.net:%d/artworks/1" % fake_web.http_port

    with patch.object(video_downloader, "extract_url", return_value=printed):
        with pytest.raises(base.ExtensionOnlySiteError):
            net.download(fake_web.url("/video/1"), use_video_downloader=True)

    assert fake_web.requests == []


def test_a_site_media_redirect_to_an_extension_only_site_is_refused():
    # A resolver's media fetch passes the same check; the refusal is not
    # turned into a media download error.
    recognized = sources.recognize("https://yande.re/post/show/1")
    resolved = base.ResolvedPost(
        site="yandere",
        site_name="yande.re",
        post_id=1,
        page_url="https://yande.re/post/show/1",
        media_url="https://files.yande.re/image/x.png",
        md5=None,
    )

    def refusing_fetch(url, **kwargs):
        kwargs["check_destination"](fetch.parse_url("https://pixiv.net/"))

    with patch.object(sources, "resolve", return_value=resolved), patch.object(
        fetch, "fetch", refusing_fetch
    ):
        with pytest.raises(base.ExtensionOnlySiteError):
            sources.download(recognized)


def test_thumbnails_keep_the_rules_of_any_other_download(fake_web):
    # Only link imports carry the policy (REQ-022 for everything else).
    _serve_extension_only_hosts(fake_web)
    fake_web.routes["/thumb"] = Route(
        status=302,
        headers={
            "Location": "http://www.pixiv.net:%d/a.png" % fake_web.http_port
        },
    )
    fake_web.routes["/a.png"] = Route(body=PNG)

    assert net.download(fake_web.url("/thumb"), resolve_posts=False) == PNG


def test_gelbooru_is_no_longer_an_import_site():
    assert "gelbooru" not in sources.usable_sites()
    assert all(resolver.SITE != "gelbooru" for resolver in sources.RESOLVERS)


# --- Page links no site resolves -------------------------------------------


def test_a_page_link_gets_a_clear_message(fake_web):
    fake_web.routes["/gallery/1"] = Route(
        headers={"Content-Type": "text/html; charset=utf-8"}, body=HTML
    )

    with pytest.raises(net.UnsupportedPageError) as ex:
        net.download(fake_web.url("/gallery/1"))

    assert str(ex.value) == (
        "Page links from media.test cannot be imported. Paste the link of "
        "the image itself, upload the file, or use the Nekomaru Importer "
        "browser extension while viewing the page."
    )


def test_a_page_is_recognized_by_its_content_too(fake_web):
    fake_web.routes["/gallery/2"] = Route(
        headers={"Content-Type": "application/octet-stream"},
        body=b"  \n<html><body>no doctype</body></html>",
    )

    with pytest.raises(net.UnsupportedPageError):
        net.download(fake_web.url("/gallery/2"))


def test_a_non_post_page_of_a_supported_site_names_the_site(fake_web):
    fake_web.routes["/posts?tags=solo"] = Route(
        headers={"Content-Type": "text/html"}, body=HTML
    )

    with pytest.raises(net.UnsupportedPageError) as ex:
        net.download("https://danbooru.donmai.us/posts?tags=solo")

    assert str(ex.value).startswith(
        "This Danbooru link is not a post page the instance can import."
    )


def test_media_labelled_as_a_page_is_still_media(fake_web):
    fake_web.routes["/image"] = Route(
        headers={"Content-Type": "text/html"}, body=PNG
    )

    assert net.download(fake_web.url("/image")) == PNG


def test_unknown_content_that_is_not_a_page_is_returned(fake_web):
    fake_web.routes["/blob"] = Route(
        headers={"Content-Type": "application/octet-stream"}, body=b"x" * 10
    )

    assert net.download(fake_web.url("/blob")) == b"x" * 10


def test_a_page_yt_dlp_cannot_extract_gets_the_clear_message(fake_web):
    fake_web.routes["/page"] = Route(
        headers={"Content-Type": "text/html"}, body=HTML
    )

    with patch.object(
        video_downloader,
        "extract_url",
        side_effect=video_downloader.ExtractionError(),
    ):
        with pytest.raises(net.UnsupportedPageError):
            net.download(fake_web.url("/page"), use_video_downloader=True)


def test_an_unavailable_video_downloader_is_still_reported(fake_web):
    fake_web.routes["/page"] = Route(
        headers={"Content-Type": "text/html"}, body=HTML
    )

    with patch.object(
        video_downloader,
        "extract_url",
        side_effect=video_downloader.Unavailable(),
    ):
        with pytest.raises(video_downloader.Unavailable):
            net.download(fake_web.url("/page"), use_video_downloader=True)
