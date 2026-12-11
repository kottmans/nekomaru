"""Tag implications applied by the server on every path to a post (T-029).

The web client's tag input adds implied tags itself; uploads from the
companion extension, URL imports and other API clients relied on it and got
none. These tests run the real post creation and edit paths, with only the
file handling replaced.
"""

from unittest.mock import patch

import pytest

from szurubooru import api, db, model
from szurubooru.func import cache
from szurubooru.tests.conftest import get_unique_name

PRIVILEGES = {
    "posts:create:identified": model.User.RANK_REGULAR,
    "posts:edit:tags": model.User.RANK_REGULAR,
    "tags:create": model.User.RANK_REGULAR,
    "tags:edit:category": model.User.RANK_POWER,
    "tags:view": model.User.RANK_REGULAR,
    "uploads:use_downloader": model.User.RANK_POWER,
}


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector(
        {
            "privileges": PRIVILEGES,
            "tag_name_regex": r"^\S+$",
            "url_import": {"tags": True, "type_categories": {}},
        }
    )
    cache.purge()


@pytest.fixture
def tags_with_implications(tag_category_factory, tag_factory):
    """character implies copyright, which implies franchise."""
    general = tag_category_factory(name="general", default=True)
    character = tag_category_factory(name="character")
    db.session.add_all([general, character])
    made = {
        "some_character": tag_factory(
            names=["some_character"], category=character
        ),
        "some_copyright": tag_factory(
            names=["some_copyright"], category=general
        ),
        "franchise": tag_factory(names=["franchise"], category=general),
    }
    made["some_character"].implications = [made["some_copyright"]]
    made["some_copyright"].implications = [made["franchise"]]
    db.session.add_all(made.values())
    db.session.flush()
    return made


def fake_content(post, content):
    post.checksum = "checksum-" + get_unique_name()
    post.type = model.Post.TYPE_IMAGE
    post.mime_type = "image/png"


def create(context_factory, user, params, files=None):
    with patch(
        "szurubooru.func.posts.update_post_content", side_effect=fake_content
    ), patch(
        "szurubooru.func.posts.generate_alternate_formats", return_value=[]
    ), patch(
        "szurubooru.func.posts.serialize_post", return_value={}
    ), patch(
        "szurubooru.func.snapshots._post_to_webhooks"
    ), patch(
        "szurubooru.func.net.download", return_value=b"downloaded"
    ):
        response = api.post_api.create_post(
            context_factory(
                params=params,
                files=files or {},
                user=user,
            )
        )
    post = db.session.query(model.Post).order_by(model.Post.post_id).all()[-1]
    return post, response


def edit(context_factory, user, post, params):
    params = dict(params, version=post.version)
    with patch("szurubooru.func.posts.serialize_post", return_value={}), patch(
        "szurubooru.func.snapshots._post_to_webhooks"
    ):
        return api.post_api.update_post(
            context_factory(params=params, user=user),
            {"post_id": post.post_id},
        )


def names_of(post):
    return sorted(tag.names[0].name for tag in post.tags)


def test_post_creation_adds_implied_tags(
    tags_with_implications, context_factory, user_factory
):
    post, _ = create(
        context_factory,
        user_factory(rank=model.User.RANK_REGULAR),
        {"safety": "safe", "tags": ["some_character", "solo"]},
        {"content": b"x"},
    )

    assert names_of(post) == [
        "franchise",
        "solo",
        "some_character",
        "some_copyright",
    ]


def test_a_post_edit_adds_the_implications_of_added_tags(
    tags_with_implications, context_factory, user_factory, post_factory
):
    user = user_factory(rank=model.User.RANK_REGULAR)
    post = post_factory()
    db.session.add(post)
    db.session.flush()
    post.version = 1

    edit(context_factory, user, post, {"tags": ["some_character"]})

    assert names_of(post) == ["franchise", "some_character", "some_copyright"]

    # Removing an implied tag later keeps it removed (as in the web client).
    edit(context_factory, user, post, {"tags": ["some_character"]})

    assert names_of(post) == ["some_character"]


def test_a_url_import_with_tag_import_adds_implied_tags(
    tags_with_implications, context_factory, user_factory
):
    post, response = create(
        context_factory,
        user_factory(rank=model.User.RANK_POWER),
        {
            "safety": "safe",
            "contentUrl": "https://media.example/image.png",
            "tags": ["Some Character", "new_general_tag"],
            "tagTypes": {
                "Some Character": "character",
                "new_general_tag": "general",
            },
        },
    )

    assert names_of(post) == [
        "franchise",
        "new_general_tag",
        "some_character",
        "some_copyright",
    ]
    # The import report covers the submitted tags only.
    assert response["tagImport"]["created"] == ["new_general_tag"]


def test_the_extension_request_adds_implied_tags(
    tags_with_implications, context_factory, user_factory
):
    # The fields the companion extension sends with an uploaded file.
    post, response = create(
        context_factory,
        user_factory(rank=model.User.RANK_REGULAR),
        {
            "tags": ["some_character"],
            "tagTypes": {"some_character": "character"},
            "safety": "safe",
            "source": "https://booru.example/post/1",
            "notes": [],
        },
        {"content": b"x"},
    )

    assert names_of(post) == ["franchise", "some_character", "some_copyright"]
    assert response["tagImport"]["created"] == []


def test_the_web_client_request_gives_the_same_tags_as_before(
    tags_with_implications, context_factory, user_factory
):
    # The web client sends the implied tags it added itself; none is doubled.
    post, _ = create(
        context_factory,
        user_factory(rank=model.User.RANK_REGULAR),
        {
            "safety": "safe",
            "tags": ["some_character", "some_copyright", "franchise"],
        },
        {"content": b"x"},
    )

    assert names_of(post) == ["franchise", "some_character", "some_copyright"]
    assert len(post.tags) == 3


def test_implied_tags_need_no_tag_creation_privilege(
    tags_with_implications, context_factory, user_factory
):
    without_create = dict(
        PRIVILEGES, **{"tags:create": model.User.RANK_ADMINISTRATOR}
    )
    with patch.dict(
        "szurubooru.config.config", {"privileges": without_create}
    ):
        post, _ = create(
            context_factory,
            user_factory(rank=model.User.RANK_REGULAR),
            {"safety": "safe", "tags": ["some_character"]},
            {"content": b"x"},
        )

    assert names_of(post) == ["franchise", "some_character", "some_copyright"]


def test_snapshots_record_the_implied_tags(
    tags_with_implications, context_factory, user_factory
):
    post, _ = create(
        context_factory,
        user_factory(rank=model.User.RANK_REGULAR),
        {"safety": "safe", "tags": ["some_character"]},
        {"content": b"x"},
    )
    snapshot = (
        db.session.query(model.Snapshot)
        .filter(model.Snapshot.resource_type == "post")
        .filter(model.Snapshot.resource_pkey == post.post_id)
        .one()
    )

    assert sorted(snapshot.data["tags"]) == [
        "franchise",
        "some_character",
        "some_copyright",
    ]
