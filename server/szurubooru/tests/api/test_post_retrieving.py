import threading
from datetime import datetime
from unittest.mock import patch

import pytest

from szurubooru import api, db, errors, model, search
from szurubooru.func import posts


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector(
        {
            "privileges": {
                "posts:list": model.User.RANK_REGULAR,
                "posts:view": model.User.RANK_REGULAR,
            },
        }
    )


def test_retrieving_multiple(user_factory, post_factory, context_factory):
    post1 = post_factory(id=1)
    post2 = post_factory(id=2)
    db.session.add_all([post1, post2])
    db.session.flush()
    with patch("szurubooru.func.posts.serialize_post"):
        posts.serialize_post.return_value = "serialized post"
        result = api.post_api.get_posts(
            context_factory(
                params={"query": "", "offset": 0},
                user=user_factory(rank=model.User.RANK_REGULAR),
            )
        )
        assert result == {
            "query": "",
            "offset": 0,
            "limit": 100,
            "total": 2,
            "results": ["serialized post", "serialized post"],
        }


def test_using_special_tokens(user_factory, post_factory, context_factory):
    auth_user = user_factory(rank=model.User.RANK_REGULAR)
    post1 = post_factory(id=1)
    post2 = post_factory(id=2)
    post1.favorited_by = [
        model.PostFavorite(user=auth_user, time=datetime.utcnow())
    ]
    db.session.add_all([post1, post2, auth_user])
    db.session.flush()
    with patch("szurubooru.func.posts.serialize_post"):
        posts.serialize_post.side_effect = (
            lambda post, *_args, **_kwargs: "serialized post %d" % post.post_id
        )
        result = api.post_api.get_posts(
            context_factory(
                params={"query": "special:fav", "offset": 0}, user=auth_user
            )
        )
        assert result == {
            "query": "special:fav",
            "offset": 0,
            "limit": 100,
            "total": 1,
            "results": ["serialized post 1"],
        }


def test_trying_to_use_special_tokens_without_logging_in(
    user_factory, context_factory, config_injector
):
    config_injector(
        {
            "privileges": {"posts:list": "anonymous"},
        }
    )
    with pytest.raises(errors.SearchError):
        api.post_api.get_posts(
            context_factory(
                params={"query": "special:fav", "offset": 0},
                user=user_factory(rank=model.User.RANK_ANONYMOUS),
            )
        )


def test_trying_to_retrieve_multiple_without_privileges(
    user_factory, context_factory
):
    with pytest.raises(errors.AuthError):
        api.post_api.get_posts(
            context_factory(
                params={"query": "", "offset": 0},
                user=user_factory(rank=model.User.RANK_ANONYMOUS),
            )
        )


def test_retrieving_single(user_factory, post_factory, context_factory):
    db.session.add(post_factory(id=1))
    db.session.flush()
    with patch("szurubooru.func.posts.serialize_post"):
        posts.serialize_post.return_value = "serialized post"
        result = api.post_api.get_post(
            context_factory(user=user_factory(rank=model.User.RANK_REGULAR)),
            {"post_id": 1},
        )
        assert result == "serialized post"


def test_trying_to_retrieve_single_non_existing(user_factory, context_factory):
    with pytest.raises(posts.PostNotFoundError):
        api.post_api.get_post(
            context_factory(user=user_factory(rank=model.User.RANK_REGULAR)),
            {"post_id": 999},
        )


def test_trying_to_retrieve_single_without_privileges(
    user_factory, context_factory
):
    with pytest.raises(errors.AuthError):
        api.post_api.get_post(
            context_factory(user=user_factory(rank=model.User.RANK_ANONYMOUS)),
            {"post_id": 999},
        )


def _voted(user, post, score):
    post.scores.append(
        model.PostScore(user=user, score=score, time=datetime(1997, 1, 1))
    )


def _ids(result):
    return [entry["id"] for entry in result["results"]]


@pytest.mark.parametrize("vote, score", [("liked", 1), ("disliked", -1)])
def test_another_users_votes_stay_refused_after_their_own_search(
    user_factory, post_factory, context_factory, vote, score
):
    # T-038: Alice's own special:liked becomes the liked:alice that Bob may
    # not search; the cache answered Bob with Alice's results.
    alice = user_factory(name="alice", rank=model.User.RANK_REGULAR)
    bob = user_factory(name="bob", rank=model.User.RANK_REGULAR)
    post = post_factory(id=1)
    db.session.add_all([alice, bob, post, post_factory(id=2)])
    db.session.flush()
    _voted(alice, post, score)
    db.session.flush()

    def search(user, query):
        return api.post_api.get_posts(
            context_factory(params={"query": query, "fields": "id"}, user=user)
        )

    with pytest.raises(errors.SearchError):
        search(bob, "%s:alice" % vote)
    assert _ids(search(alice, "special:%s" % vote)) == [1]
    with pytest.raises(errors.SearchError):
        search(bob, "%s:alice" % vote)


def test_concurrent_searches_each_use_their_own_user(
    separate_schema_sessions, user_factory, post_factory, context_factory
):
    # T-038: one search configuration serves every thread. Both requests
    # set their user before either reads it.
    with patch("szurubooru.db.session", separate_schema_sessions):
        voters = [user_factory(name=name) for name in ("alice", "bob")]
        liked = [post_factory(), post_factory()]
        db.session.add_all(voters + liked)
        db.session.flush()
        for voter, post in zip(voters, liked):
            _voted(voter, post, 1)
        db.session.commit()
        expected = {"alice": [liked[0].post_id], "bob": [liked[1].post_id]}
        db.session.remove()

        both_set = threading.Barrier(2, timeout=10)
        parse = search.parser.Parser.parse

        def parse_once_both_are_set(parser, text):
            both_set.wait()
            return parse(parser, text)

        results = {}

        def request(name):
            try:
                results[name] = _ids(
                    api.post_api.get_posts(
                        context_factory(
                            params={"query": "special:liked", "fields": "id"},
                            user=user_factory(name=name),
                        )
                    )
                )
            finally:
                db.session.remove()

        with patch.object(
            search.parser.Parser, "parse", parse_once_both_are_set
        ):
            threads = [
                threading.Thread(target=request, args=(name,))
                for name in expected
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=30)

    assert results == expected
