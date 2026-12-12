import unittest.mock
from datetime import datetime

import pytest

from szurubooru import api, db, errors, model, search
from szurubooru.func import cache


def test_retrieving_from_cache():
    config = search.configs.PostSearchConfig()
    with unittest.mock.patch("szurubooru.func.cache.has"), unittest.mock.patch(
        "szurubooru.func.cache.get"
    ):
        cache.has.side_effect = lambda *args: True
        cache.get.return_value = (0, ())
        executor = search.Executor(config)
        executor.execute("safety:safe", 1, 10)
        assert cache.get.called


def test_a_refused_search_is_refused_before_the_cache_is_read():
    # T-038: the cache must not answer a search its checks refuse.
    config = search.configs.PostSearchConfig()
    with unittest.mock.patch("szurubooru.func.cache.has"), unittest.mock.patch(
        "szurubooru.func.cache.get"
    ):
        cache.has.side_effect = lambda *args: True
        cache.get.return_value = (0, ())
        executor = search.Executor(config)
        with pytest.raises(errors.SearchError):
            executor.execute("test:whatever", 1, 10)
        assert not cache.get.called


def test_putting_equivalent_queries_into_cache():
    config = search.configs.PostSearchConfig()
    with unittest.mock.patch("szurubooru.func.cache.has"), unittest.mock.patch(
        "szurubooru.func.cache.put"
    ):
        hashes = []

        def appender(key, _value):
            hashes.append(key)

        cache.has.side_effect = lambda *args: False
        cache.put.side_effect = appender
        executor = search.Executor(config)
        executor.execute("safety:safe test", 1, 10)
        executor.execute("safety:safe  test", 1, 10)
        executor.execute("safety:safe test ", 1, 10)
        executor.execute(" safety:safe test", 1, 10)
        executor.execute(" SAFETY:safe test", 1, 10)
        executor.execute("test safety:safe", 1, 10)
        assert len(hashes) == 6
        assert len(set(hashes)) == 1


def test_putting_non_equivalent_queries_into_cache():
    config = search.configs.PostSearchConfig()
    with unittest.mock.patch("szurubooru.func.cache.has"), unittest.mock.patch(
        "szurubooru.func.cache.put"
    ):
        hashes = []

        def appender(key, _value):
            hashes.append(key)

        cache.has.side_effect = lambda *args: False
        cache.put.side_effect = appender
        executor = search.Executor(config)
        args = [
            ("", 1, 10),
            ("creation-time:2016", 1, 10),
            ("creation-time:2015", 1, 10),
            ("creation-time:2016-01", 1, 10),
            ("creation-time:2016-02", 1, 10),
            ("creation-time:2016-01-01", 1, 10),
            ("creation-time:2016-01-02", 1, 10),
            ("tag-count:1,3", 1, 10),
            ("tag-count:1,2", 1, 10),
            ("tag-count:1", 1, 10),
            ("tag-count:1..3", 1, 10),
            ("tag-count:1..4", 1, 10),
            ("tag-count:2..3", 1, 10),
            ("tag-count:1..", 1, 10),
            ("tag-count:2..", 1, 10),
            ("tag-count:..3", 1, 10),
            ("tag-count:..4", 1, 10),
            ("-tag-count:1..3", 1, 10),
            ("-tag-count:1..4", 1, 10),
            ("-tag-count:2..3", 1, 10),
            ("-tag-count:1..", 1, 10),
            ("-tag-count:2..", 1, 10),
            ("-tag-count:..3", 1, 10),
            ("-tag-count:..4", 1, 10),
            ("safety:safe", 1, 10),
            ("safety:safe", 1, 20),
            ("safety:safe", 2, 10),
            ("safety:sketchy", 1, 10),
            ("safety:safe test", 1, 10),
            ("-safety:safe", 1, 10),
            ("-safety:safe", 1, 20),
            ("-safety:safe", 2, 10),
            ("-safety:sketchy", 1, 10),
            ("-safety:safe test", 1, 10),
            ("safety:safe -test", 1, 10),
            ("-test", 1, 10),
        ]
        for arg in args:
            executor.execute(*arg)
        assert len(hashes) == len(args)
        assert len(set(hashes)) == len(args)


@pytest.mark.parametrize(
    "input",
    [
        "special:fav",
        "special:liked",
        "special:disliked",
        "-special:fav",
        "-special:liked",
        "-special:disliked",
    ],
)
def test_putting_auth_dependent_queries_into_cache(user_factory, input):
    config = search.configs.PostSearchConfig()
    with unittest.mock.patch("szurubooru.func.cache.has"), unittest.mock.patch(
        "szurubooru.func.cache.put"
    ):
        hashes = []

        def appender(key, _value):
            hashes.append(key)

        cache.has.side_effect = lambda *args: False
        cache.put.side_effect = appender
        executor = search.Executor(config)

        executor.config.user = user_factory()
        executor.execute(input, 1, 1)
        assert len(set(hashes)) == 1

        executor.config.user = user_factory()
        executor.execute(input, 1, 1)
        assert len(set(hashes)) == 2

        executor.execute(input, 1, 1)
        assert len(set(hashes)) == 2


def _listing(context_factory, user_factory, fields):
    """GET /posts/ as a request does it: in a session closed when it ends."""
    try:
        return api.post_api.get_posts(
            context_factory(
                params={"query": "", "fields": fields}, user=user_factory()
            )
        )
    finally:
        db.session.remove()


def _holds_entity(value):
    if isinstance(value, model.Base):
        return True
    if isinstance(value, (tuple, list)):
        return any(_holds_entity(part) for part in value)
    return False


def _tagged_posts(post_factory, count):
    tag = model.Tag()
    tag.names = [model.TagName("cat", 0)]
    tag.category = db.session.query(model.TagCategory).one()
    tag.creation_time = datetime(1996, 1, 1)
    created = [post_factory() for _ in range(count)]
    for post in created:
        post.tags = [tag]
    db.session.add_all(created)
    db.session.commit()
    ids = sorted((post.post_id for post in created), reverse=True)
    db.session.remove()
    return ids


def test_a_repeated_search_loads_its_results_in_its_own_session(
    separate_schema_sessions,
    config_injector,
    post_factory,
    user_factory,
    context_factory,
):
    # T-037: the second request asks for what the first did not load, the
    # tags' category, after the first request's session closed.
    config_injector({"privileges": {"posts:list": model.User.RANK_REGULAR}})
    with unittest.mock.patch(
        "szurubooru.db.session", separate_schema_sessions
    ):
        newer, older = _tagged_posts(post_factory, 2)
        first = _listing(context_factory, user_factory, "id")
        second = _listing(context_factory, user_factory, "id,tags")
        # Only what no session owns is kept between requests.
        kept = [item.value for item in cache._CACHE.item_list]
        assert (2, (newer, older)) in kept
        assert not any(_holds_entity(value) for value in kept)

    assert first["results"] == [{"id": newer}, {"id": older}]
    tags = [{"names": ["cat"], "category": "default", "usages": 2}]
    assert second["total"] == 2
    assert second["results"] == [
        {"id": newer, "tags": tags},
        {"id": older, "tags": tags},
    ]


def test_a_result_deleted_since_it_was_cached_is_left_out(
    separate_schema_sessions,
    config_injector,
    post_factory,
    user_factory,
    context_factory,
    tmpdir,
):
    # A deletion clears the cache before it commits; a search in between
    # caches the post it is deleting.
    config_injector(
        {
            "privileges": {"posts:list": model.User.RANK_REGULAR},
            "data_dir": str(tmpdir),
            "secret": "test",
            "delete_source_files": False,
        }
    )
    with unittest.mock.patch(
        "szurubooru.db.session", separate_schema_sessions
    ):
        newer, older = _tagged_posts(post_factory, 2)
        _listing(context_factory, user_factory, "id")
        db.session.delete(db.session.get(model.Post, newer))
        db.session.commit()
        db.session.remove()
        result = _listing(context_factory, user_factory, "id")

    assert result["results"] == [{"id": older}]
