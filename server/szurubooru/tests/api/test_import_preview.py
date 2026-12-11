"""POST /api/posts/import-preview and the source of resolved posts (T-009)."""

import json
from unittest.mock import patch

import pytest

from szurubooru import api, db, errors, model
from szurubooru.func import net, posts
from szurubooru.func.sources import base, limiter
from szurubooru.tests.fake_web import Route


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector(
        {
            "user_agent": None,
            "max_dl_filesize": 1000,
            "privileges": {
                "posts:create:anonymous": model.User.RANK_POWER,
                "posts:create:identified": model.User.RANK_REGULAR,
                "uploads:use_downloader": model.User.RANK_POWER,
                "tags:view": model.User.RANK_REGULAR,
                "tags:edit:category": model.User.RANK_POWER,
            },
        }
    )


@pytest.fixture(autouse=True)
def quick_limiter(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(limiter, "sleep", lambda seconds: None)
    yield
    limiter.reset()


def preview(context_factory, user, url):
    return api.post_api.preview_import(
        context_factory(params={"contentUrl": url}, user=user)
    )


def test_preview_needs_a_post_creation_privilege(
    context_factory, user_factory
):
    with pytest.raises(errors.AuthError):
        preview(
            context_factory,
            user_factory(rank=model.User.RANK_ANONYMOUS),
            "https://danbooru.donmai.us/posts/1",
        )


def test_preview_of_another_url_makes_no_request(
    fake_web, context_factory, user_factory
):
    result = preview(
        context_factory, user_factory(), "https://media.test/image.png"
    )

    assert result == {"recognized": False}
    assert fake_web.requests == []


def test_preview_asks_the_api_and_downloads_no_media(
    fake_web, context_factory, user_factory
):
    fake_web.routes["/posts/5.json"] = Route(
        body=json.dumps(
            {"id": 5, "file_url": "https://cdn.donmai.us/original/x.png"}
        ).encode()
    )

    result = preview(
        context_factory, user_factory(), "https://danbooru.donmai.us/posts/5"
    )

    assert result == {
        "recognized": True,
        "site": "danbooru",
        "siteName": "Danbooru",
        "postId": 5,
        "pageUrl": "https://danbooru.donmai.us/posts/5",
        "tags": [],
    }
    assert [r["path"] for r in fake_web.requests] == ["/posts/5.json"]


def test_preview_reports_resolution_errors(
    fake_web, context_factory, user_factory
):
    fake_web.routes["/posts/5.json"] = Route(404, body=b"{}")

    with pytest.raises(base.PostNotFoundError):
        preview(
            context_factory,
            user_factory(),
            "https://danbooru.donmai.us/posts/5",
        )


def test_a_resolved_post_gets_its_canonical_page_as_source(
    context_factory, post_factory, user_factory
):
    post = post_factory()
    db.session.add(post)
    db.session.flush()
    with patch("szurubooru.func.net.download"), patch(
        "szurubooru.func.posts.serialize_post"
    ), patch("szurubooru.func.posts.create_post"), patch(
        "szurubooru.func.posts.update_post_source"
    ), patch(
        "szurubooru.func.snapshots._post_to_webhooks"
    ):
        net.download.return_value = b"content"
        posts.create_post.return_value = [post, []]
        api.post_api.create_post(
            context_factory(
                params={
                    "safety": "safe",
                    "contentUrl": "https://danbooru.donmai.us/posts/5?q=x",
                },
                user=user_factory(),
            )
        )
        posts.update_post_source.assert_called_once_with(
            post, "https://danbooru.donmai.us/posts/5"
        )


@pytest.mark.parametrize(
    "url",
    [
        "https://gelbooru.com/index.php?page=post&s=view&id=1",
        "https://www.pixiv.net/artworks/1",
    ],
)
def test_preview_of_an_extension_only_site_is_refused(
    fake_web, context_factory, user_factory, url
):
    with pytest.raises(base.ExtensionOnlySiteError) as ex:
        preview(context_factory, user_factory(), url)

    assert "Nekomaru Importer browser extension" in str(ex.value)
    assert fake_web.requests == []
