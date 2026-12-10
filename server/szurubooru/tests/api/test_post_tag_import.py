"""Importing tags with their types through post creation and edits (T-017)."""

from unittest.mock import patch

import pytest

from szurubooru import api, db, errors, model
from szurubooru.func import cache, posts, tag_import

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
def categories(tag_category_factory):
    made = {
        name: tag_category_factory(name=name, default=(name == "general"))
        for name in ["general", "artist", "character", "copyright", "faults"]
    }
    db.session.add_all(made.values())
    db.session.flush()
    return made


def edit_tags(context_factory, post, user, tags, tag_types=None):
    params = {"version": post.version, "tags": tags}
    if tag_types is not None:
        params["tagTypes"] = tag_types
    with patch("szurubooru.func.posts.serialize_post", return_value={}), patch(
        "szurubooru.func.snapshots._post_to_webhooks"
    ):
        return api.post_api.update_post(
            context_factory(params=params, user=user),
            {"post_id": post.post_id},
        )


@pytest.fixture
def saved_post(post_factory):
    post = post_factory()
    db.session.add(post)
    db.session.flush()
    post.version = 1
    return post


def category_of(name):
    tag = (
        db.session.query(model.Tag)
        .join(model.TagName)
        .filter(model.TagName.name == name)
        .one()
    )
    return tag.category.name


# --- Name handling ---------------------------------------------------------


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Blue Hair", "blue_hair"),
        ("  Long   Hair ", "long_hair"),
        ("_odd_", "odd"),
        ("re:zero", "re:zero"),
        ("Hatsune\tMiku", "hatsune_miku"),
    ],
)
def test_names_take_danbooru_form(name, expected):
    assert tag_import.normalize(name) == expected


def test_planning_merges_and_rejects_typed_names(config_injector):
    plan = tag_import.plan(
        ["Blue Hair", "blue_hair", "___", "plain Tag"],
        {"Blue Hair": "general", "blue_hair": None, "___": "meta"},
    )

    assert plan.names == ["blue_hair", "plain Tag"]
    assert plan.typed == {"blue_hair": "general"}
    assert plan.merged == ["blue_hair"]
    assert plan.rejected == [
        {"name": "___", "reason": "not a valid tag name here"}
    ]


# --- Categories ------------------------------------------------------------


def test_types_select_categories_through_the_mapping(
    categories, config_injector
):
    config_injector(
        {
            "privileges": PRIVILEGES,
            "url_import": {"type_categories": {"meta": "faults", "x": "none"}},
        }
    )
    assert tag_import.category_for("meta") == "faults"
    assert tag_import.category_for("Artist") == "artist"
    assert tag_import.category_for("x") is None
    assert tag_import.category_for("species") is None
    assert tag_import.category_for(None) is None


def test_new_tags_are_created_in_their_types_category(
    categories, saved_post, context_factory, user_factory
):
    response = edit_tags(
        context_factory,
        saved_post,
        user_factory(rank=model.User.RANK_REGULAR),
        ["Some Artist", "solo", "unknown_kind", "untyped"],
        {"Some Artist": "artist", "solo": "general", "unknown_kind": "lore"},
    )

    assert category_of("some_artist") == "artist"
    assert category_of("solo") == "general"
    assert category_of("unknown_kind") == "general"
    assert category_of("untyped") == "general"
    report = response["tagImport"]
    assert report["enabled"] is True
    assert sorted(report["created"]) == ["solo", "some_artist", "unknown_kind"]
    assert sorted(report["leftInDefault"]) == ["solo", "unknown_kind"]
    assert report["categorized"] == []


def test_an_existing_name_or_alias_attaches_that_tag(
    categories, saved_post, tag_factory, context_factory, user_factory
):
    existing = tag_factory(
        names=["kawaragi_momoka", "momoka"], category=categories["character"]
    )
    db.session.add(existing)
    db.session.flush()

    edit_tags(
        context_factory,
        saved_post,
        user_factory(rank=model.User.RANK_REGULAR),
        ["Momoka"],
        {"Momoka": "character"},
    )

    assert [t.tag_id for t in saved_post.tags] == [existing.tag_id]
    assert db.session.query(model.Tag).count() == 1


@pytest.mark.parametrize(
    "rank,expected",
    [(model.User.RANK_POWER, "artist"), (model.User.RANK_REGULAR, "general")],
)
def test_a_default_category_tag_moves_only_with_the_privilege(
    categories,
    saved_post,
    tag_factory,
    context_factory,
    user_factory,
    rank,
    expected,
):
    tag = tag_factory(names=["some_artist"], category=categories["general"])
    db.session.add(tag)
    db.session.flush()

    response = edit_tags(
        context_factory,
        saved_post,
        user_factory(rank=rank),
        ["some_artist"],
        {"some_artist": "artist"},
    )

    assert category_of("some_artist") == expected
    report = response["tagImport"]
    if expected == "artist":
        assert report["categorized"] == ["some_artist"]
    else:
        assert report["leftInDefault"] == ["some_artist"]


def test_aliases_of_one_tag_take_the_first_known_type(
    categories, saved_post, tag_factory, context_factory, user_factory
):
    tag = tag_factory(
        names=["kawaragi_momoka", "momoka"], category=categories["general"]
    )
    db.session.add(tag)
    db.session.flush()

    # The first alias came without a type; the second, a later name of the
    # same tag, with one.
    response = edit_tags(
        context_factory,
        saved_post,
        user_factory(rank=model.User.RANK_POWER),
        ["kawaragi_momoka", "momoka"],
        {"kawaragi_momoka": None, "momoka": "character"},
    )

    assert category_of("kawaragi_momoka") == "character"
    report = response["tagImport"]
    assert report["categorized"] == ["kawaragi_momoka"]
    assert report["merged"] == ["momoka"]
    assert report["leftInDefault"] == []


@pytest.mark.parametrize(
    "tags,tag_types,expected",
    [
        # The first spelling is untyped; a later spelling of the same name
        # brings "character", but an alias before it brought "artist".
        (
            ["Kawaragi_Momoka", "momoka", "kawaragi momoka"],
            {
                "Kawaragi_Momoka": None,
                "momoka": "artist",
                "kawaragi momoka": "character",
            },
            "artist",
        ),
        # The same, with the spelling's type first.
        (
            ["Kawaragi_Momoka", "kawaragi momoka", "momoka"],
            {
                "Kawaragi_Momoka": None,
                "kawaragi momoka": "character",
                "momoka": "artist",
            },
            "character",
        ),
    ],
)
def test_spellings_and_aliases_together_take_the_first_known_type(
    categories,
    saved_post,
    tag_factory,
    context_factory,
    user_factory,
    tags,
    tag_types,
    expected,
):
    tag = tag_factory(
        names=["kawaragi_momoka", "momoka"], category=categories["general"]
    )
    db.session.add(tag)
    db.session.flush()

    response = edit_tags(
        context_factory,
        saved_post,
        user_factory(rank=model.User.RANK_POWER),
        tags,
        tag_types,
    )

    assert category_of("kawaragi_momoka") == expected
    report = response["tagImport"]
    assert report["categorized"] == ["kawaragi_momoka"]
    assert sorted(report["merged"]) == ["kawaragi momoka", "momoka"]


def test_moving_a_tag_bumps_its_version(
    categories, saved_post, tag_factory, context_factory, user_factory
):
    tag = tag_factory(names=["some_artist"], category=categories["general"])
    db.session.add(tag)
    db.session.flush()
    read_before = tag.version

    edit_tags(
        context_factory,
        saved_post,
        user_factory(rank=model.User.RANK_POWER),
        ["some_artist"],
        {"some_artist": "artist"},
    )

    assert tag.version == read_before + 1
    # An edit based on the version read before the import is refused.
    with patch("szurubooru.func.snapshots._post_to_webhooks"):
        with pytest.raises(errors.IntegrityError):
            api.tag_api.update_tag(
                context_factory(
                    params={"version": read_before, "category": "general"},
                    user=user_factory(rank=model.User.RANK_ADMINISTRATOR),
                ),
                {"tag_name": "some_artist"},
            )
    assert category_of("some_artist") == "artist"


def test_a_tag_in_another_category_is_never_changed(
    categories, saved_post, tag_factory, context_factory, user_factory
):
    tag = tag_factory(names=["some_artist"], category=categories["copyright"])
    db.session.add(tag)
    db.session.flush()

    response = edit_tags(
        context_factory,
        saved_post,
        user_factory(rank=model.User.RANK_ADMINISTRATOR),
        ["some_artist"],
        {"some_artist": "artist"},
    )

    assert category_of("some_artist") == "copyright"
    assert response["tagImport"]["categorized"] == []
    assert response["tagImport"]["leftInDefault"] == []


def test_creating_still_needs_tags_create(
    categories, saved_post, context_factory, user_factory, config_injector
):
    config_injector(
        {
            "privileges": {**PRIVILEGES, "tags:create": model.User.RANK_POWER},
            "tag_name_regex": r"^\S+$",
            "url_import": {"tags": True},
        }
    )
    with pytest.raises(errors.AuthError):
        edit_tags(
            context_factory,
            saved_post,
            user_factory(rank=model.User.RANK_REGULAR),
            ["new_artist"],
            {"new_artist": "artist"},
        )


def test_tag_edits_still_need_posts_edit_tags(
    categories, saved_post, context_factory, user_factory, config_injector
):
    config_injector(
        {
            "privileges": {
                **PRIVILEGES,
                "posts:edit:tags": model.User.RANK_POWER,
            },
            "tag_name_regex": r"^\S+$",
            "url_import": {"tags": True},
        }
    )
    with pytest.raises(errors.AuthError):
        edit_tags(
            context_factory,
            saved_post,
            user_factory(rank=model.User.RANK_REGULAR),
            ["solo"],
            {"solo": "general"},
        )


# --- Requests without types, and the setting -------------------------------


def test_requests_without_tag_types_behave_as_before(
    categories, saved_post, context_factory, user_factory
):
    response = edit_tags(
        context_factory,
        saved_post,
        user_factory(rank=model.User.RANK_POWER),
        ["Some_Artist"],
    )

    assert category_of("Some_Artist") == "general"
    assert "tagImport" not in response


def test_with_the_setting_off_types_are_ignored(
    categories, saved_post, context_factory, user_factory, config_injector
):
    config_injector(
        {
            "privileges": PRIVILEGES,
            "tag_name_regex": r"^\S+$",
            "url_import": {"tags": False},
        }
    )

    response = edit_tags(
        context_factory,
        saved_post,
        user_factory(rank=model.User.RANK_POWER),
        ["Some_Artist"],
        {"Some_Artist": "artist"},
    )

    assert category_of("Some_Artist") == "general"
    assert response["tagImport"] == {"enabled": False}


def test_post_creation_applies_the_same_rules(
    categories, post_factory, context_factory, user_factory
):
    post = post_factory()
    db.session.add(post)
    db.session.flush()

    def create(content, names, user):
        return post, posts.update_post_tags(post, names)

    with patch("szurubooru.func.posts.create_post", side_effect=create), patch(
        "szurubooru.func.posts.serialize_post", return_value={}
    ), patch("szurubooru.func.net.download", return_value=b"x"), patch(
        "szurubooru.func.posts.update_post_content"
    ), patch(
        "szurubooru.func.posts.generate_alternate_formats", return_value=[]
    ), patch(
        "szurubooru.func.snapshots._post_to_webhooks"
    ):
        response = api.post_api.create_post(
            context_factory(
                params={
                    "safety": "safe",
                    "tags": ["Some Artist", "solo"],
                    "tagTypes": {"Some Artist": "artist", "solo": "general"},
                },
                files={"content": b"x"},
                user=user_factory(rank=model.User.RANK_REGULAR),
            )
        )

    assert category_of("some_artist") == "artist"
    assert sorted(response["tagImport"]["created"]) == ["solo", "some_artist"]


def test_tag_types_must_be_an_object(
    categories, saved_post, context_factory, user_factory
):
    with pytest.raises(errors.ValidationError):
        edit_tags(
            context_factory,
            saved_post,
            user_factory(rank=model.User.RANK_POWER),
            ["solo"],
            ["solo", "general"],
        )


# --- The preview -----------------------------------------------------------


def test_preview_shows_existing_tags_only_with_tags_view(
    categories, tag_factory, user_factory, config_injector
):
    tag = tag_factory(names=["some_artist"], category=categories["general"])
    db.session.add(tag)
    db.session.flush()
    resolved = [("some_artist", "artist"), ("Blue Hair", "general")]

    entries = tag_import.preview(
        resolved, user_factory(rank=model.User.RANK_POWER)
    )
    assert entries == [
        {
            "name": "some_artist",
            "type": "artist",
            "exists": True,
            "category": "general",
            "plannedCategory": "artist",
        },
        {
            "name": "blue_hair",
            "type": "general",
            "exists": False,
            "category": None,
            "plannedCategory": "general",
        },
    ]

    config_injector(
        {
            "privileges": {
                **PRIVILEGES,
                "tags:view": model.User.RANK_ADMINISTRATOR,
            },
            "url_import": {"tags": True},
        }
    )
    entries = tag_import.preview(
        resolved, user_factory(rank=model.User.RANK_POWER)
    )
    assert entries == [
        {"name": "some_artist", "type": "artist"},
        {"name": "blue_hair", "type": "general"},
    ]
    assert category_of("some_artist") == "general"
