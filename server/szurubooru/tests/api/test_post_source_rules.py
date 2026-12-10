"""A URL content was fetched from never becomes a post source (T-008, SEC-001).

These run the real handlers, guarded fetch and staged uploads against the
fake web, with synthetic secret markers in the fetch URLs, and read the saved
source and the snapshots back from the database.
"""

import json
import os
from unittest.mock import patch

import pytest

from szurubooru import api, db, errors, model
from szurubooru.func import fetch, file_uploads, posts
from szurubooru.func.sources import limiter
from szurubooru.tests.fake_web import Route

MARK = "synthetic-secret-marker"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x05" * 64


@pytest.fixture(autouse=True)
def inject_config(config_injector, tmpdir):
    config_injector(
        {
            "data_dir": str(tmpdir.mkdir("data")),
            "max_dl_filesize": 10000,
            "user_agent": None,
            "privileges": {
                "posts:create:identified": model.User.RANK_REGULAR,
                "posts:edit:content": model.User.RANK_REGULAR,
                "posts:edit:source": model.User.RANK_POWER,
                "uploads:create": model.User.RANK_REGULAR,
                "uploads:use_downloader": model.User.RANK_POWER,
                "tags:create": model.User.RANK_REGULAR,
            },
            "url_import": {"tags": True},
        }
    )


@pytest.fixture(autouse=True)
def default_category(tag_category_factory):
    db.session.add(tag_category_factory(name="general", default=True))
    db.session.flush()


@pytest.fixture(autouse=True)
def quick_limiter(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(limiter, "sleep", lambda seconds: None)
    yield
    limiter.reset()


@pytest.fixture
def marked(fake_web):
    """A media URL with markers in its path and query, and a redirect to it."""
    path = "/%s/a.png?token=%s" % (MARK, MARK)
    fake_web.routes[path] = Route(body=PNG)
    fake_web.routes["/go?k=%s" % MARK] = Route(302, {"Location": path})
    return {
        "url": fake_web.url(path),
        "redirect": fake_web.url("/go?k=%s" % MARK),
    }


def create(context_factory, post_factory, user, params, files=None):
    post = post_factory()
    db.session.add(post)
    db.session.flush()

    def fake_create(content, names, owner):
        return post, posts.update_post_tags(post, names)

    with patch(
        "szurubooru.func.posts.create_post", side_effect=fake_create
    ), patch("szurubooru.func.posts.serialize_post", return_value={}), patch(
        "szurubooru.func.posts.update_post_content"
    ), patch(
        "szurubooru.func.posts.generate_alternate_formats", return_value=[]
    ), patch(
        "szurubooru.func.snapshots._post_to_webhooks"
    ):
        api.post_api.create_post(
            context_factory(
                params={"safety": "safe", **params},
                files=files or {},
                user=user,
            )
        )
    return post


def saved_source(post):
    db.session.expire_all()
    return db.session.query(model.Post).get(post.post_id).source


def snapshot_text():
    return json.dumps(
        [s.data for s in db.session.query(model.Snapshot).all()], default=str
    )


def test_a_direct_url_given_as_source_is_not_saved(
    marked, context_factory, post_factory, user_factory
):
    post = create(
        context_factory,
        post_factory,
        user_factory(),
        {"contentUrl": marked["url"], "source": marked["url"]},
    )

    assert saved_source(post) is None
    assert MARK not in snapshot_text()


def test_only_the_fetch_url_is_removed_from_a_multi_entry_source(
    marked, context_factory, post_factory, user_factory
):
    source = "https://artist.example/works/1\n%s#frag\nA scan from a book" % (
        marked["url"].replace("http://media.test", "HTTP://MEDIA.TEST")
    )

    post = create(
        context_factory,
        post_factory,
        user_factory(),
        {"contentUrl": marked["url"], "source": source},
    )

    assert saved_source(post) == (
        "https://artist.example/works/1\nA scan from a book"
    )
    assert MARK not in snapshot_text()


def test_every_url_of_a_redirect_chain_is_removed(
    marked, context_factory, post_factory, user_factory
):
    source = "%s\n%s\nhttps://artist.example/" % (
        marked["redirect"],
        marked["url"],
    )

    post = create(
        context_factory,
        post_factory,
        user_factory(),
        {"contentUrl": marked["redirect"], "source": source},
    )

    assert saved_source(post) == "https://artist.example/"


def test_a_direct_url_without_a_source_gets_none(
    marked, context_factory, post_factory, user_factory
):
    post = create(
        context_factory,
        post_factory,
        user_factory(),
        {"contentUrl": marked["url"]},
    )

    assert saved_source(post) is None


def test_a_resolved_post_gets_its_canonical_page(
    fake_web, context_factory, post_factory, user_factory
):
    fake_web.routes["/posts/9.json"] = Route(
        body=json.dumps(
            {"id": 9, "file_url": "https://cdn.donmai.us/original/9.png"}
        ).encode()
    )
    fake_web.routes["/original/9.png"] = Route(body=PNG)
    canonical = "https://danbooru.donmai.us/posts/9"

    without = create(
        context_factory,
        post_factory,
        user_factory(),
        {"contentUrl": canonical + "?q=" + MARK},
    )
    # The submitted URL is a fetch URL, but the canonical page is built from
    # the site and ID and is added back when nothing else remains.
    given = create(
        context_factory,
        post_factory,
        user_factory(),
        {"contentUrl": canonical, "source": canonical},
    )

    assert saved_source(without) == canonical
    assert saved_source(given) == canonical
    assert MARK not in snapshot_text()


def test_a_token_staged_by_url_carries_its_fetch_chain(
    marked, context_factory, post_factory, user_factory
):
    user = user_factory()
    token = api.upload_api.create_temporary_file(
        context_factory(params={"contentUrl": marked["redirect"]}, user=user)
    )["token"]
    assert file_uploads.TOKEN.fullmatch(token)

    post = create(
        context_factory,
        post_factory,
        user,
        {
            "contentToken": token,
            "source": "%s\n%s\nhttps://artist.example/"
            % (marked["redirect"], marked["url"]),
        },
    )

    assert saved_source(post) == "https://artist.example/"
    assert MARK not in snapshot_text()


def test_a_token_staged_from_bytes_keeps_the_clients_source(
    context_factory, post_factory, user_factory
):
    user = user_factory()
    token = api.upload_api.create_temporary_file(
        context_factory(files={"content": PNG}, user=user)
    )["token"]

    post = create(
        context_factory,
        post_factory,
        user,
        {"contentToken": token, "source": "https://artist.example/1"},
    )

    assert saved_source(post) == "https://artist.example/1"


def test_identical_bytes_staged_twice_get_separate_records(
    marked, context_factory, user_factory
):
    user = user_factory()
    by_url = api.upload_api.create_temporary_file(
        context_factory(params={"contentUrl": marked["url"]}, user=user)
    )["token"]
    by_bytes = api.upload_api.create_temporary_file(
        context_factory(files={"content": PNG}, user=user)
    )["token"]

    assert by_url != by_bytes
    assert file_uploads.get(by_url)[1].matches(marked["url"])
    assert not file_uploads.get(by_bytes)[1].matches(marked["url"])


@pytest.mark.parametrize("damage", ["record missing", "record unreadable"])
def test_a_token_without_a_usable_record_is_expired(
    marked,
    context_factory,
    post_factory,
    user_factory,
    config_injector,
    damage,
):
    user = user_factory()
    token = api.upload_api.create_temporary_file(
        context_factory(params={"contentUrl": marked["url"]}, user=user)
    )["token"]
    from szurubooru import config

    record = os.path.join(
        config.config["data_dir"], "temporary-uploads", token + ".json"
    )
    if damage == "record missing":
        os.unlink(record)
    else:
        with open(record, "w") as handle:
            handle.write("{not json")
    posts_before = db.session.query(model.Post).count()

    with pytest.raises(errors.MissingOrExpiredRequiredFileError):
        create(
            context_factory,
            post_factory,
            user,
            {"contentToken": token, "source": marked["url"]},
        )
    assert db.session.query(model.Snapshot).count() == 0
    assert db.session.query(model.Post).count() == posts_before + 1  # unsaved


@pytest.mark.parametrize(
    "token",
    ["../posts/1_abcdef", "0" * 40, "a" * 44, "", "%2e%2e%2fx" + "a" * 34],
)
def test_malformed_tokens_are_never_read(token):
    assert file_uploads.get(token) is None


def test_purging_removes_both_parts(marked, context_factory, user_factory):
    token = api.upload_api.create_temporary_file(
        context_factory(
            params={"contentUrl": marked["url"]}, user=user_factory()
        )
    )["token"]
    with patch.object(file_uploads, "MAX_MINUTES", -1):
        file_uploads.purge_old_uploads()

    from szurubooru import config

    directory = os.path.join(config.config["data_dir"], "temporary-uploads")
    assert not any(name.startswith(token) for name in os.listdir(directory))


def test_a_content_edit_without_a_source_keeps_it(
    marked, context_factory, post_factory, user_factory
):
    post = post_factory()
    post.source = "https://artist.example/original"
    db.session.add(post)
    db.session.flush()

    with patch("szurubooru.func.posts.serialize_post", return_value={}), patch(
        "szurubooru.func.posts.update_post_content"
    ), patch("szurubooru.func.snapshots._post_to_webhooks"):
        api.post_api.update_post(
            context_factory(
                params={"version": post.version, "contentUrl": marked["url"]},
                user=user_factory(rank=model.User.RANK_REGULAR),
            ),
            {"post_id": post.post_id},
        )

    assert saved_source(post) == "https://artist.example/original"


def test_an_explicit_source_on_edit_needs_the_privilege_and_is_filtered(
    marked, context_factory, post_factory, user_factory
):
    refused, allowed = post_factory(), post_factory()
    db.session.add_all([refused, allowed])
    db.session.flush()
    params = {
        "contentUrl": marked["url"],
        "source": "%s\nhttps://artist.example/" % marked["url"],
    }

    def edit(post, rank):
        with patch(
            "szurubooru.func.posts.serialize_post", return_value={}
        ), patch("szurubooru.func.posts.update_post_content"), patch(
            "szurubooru.func.snapshots._post_to_webhooks"
        ):
            api.post_api.update_post(
                context_factory(
                    params={"version": post.version, **params},
                    user=user_factory(rank=rank),
                ),
                {"post_id": post.post_id},
            )

    with pytest.raises(errors.AuthError):
        edit(refused, model.User.RANK_REGULAR)
    edit(allowed, model.User.RANK_POWER)

    assert saved_source(allowed) == "https://artist.example/"


@pytest.mark.parametrize(
    "a,b,same",
    [
        ("https://Example.COM/a?b=1", "https://example.com/a?b=1", True),
        ("https://example.com:443/a", "https://example.com/a", True),
        ("https://example.com/a#x", "https://example.com/a", True),
        ("https://user:pw@example.com/a", "https://example.com/a", True),
        ("https://example.com/a?b=1", "https://example.com/a?b=2", False),
        ("https://example.com/a", "http://example.com/a", False),
        ("https://example.com:8443/a", "https://example.com/a", False),
        ("a note", "a note", None),
    ],
)
def test_url_comparison(a, b, same):
    left, right = fetch.comparable_url(a), fetch.comparable_url(b)
    if same is None:
        assert left is None and right is None
    else:
        assert (left == right) is same
