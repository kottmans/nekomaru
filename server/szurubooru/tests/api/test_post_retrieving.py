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
        account_ids = {voter.name: voter.user_id for voter in voters}
        db.session.remove()

        both_set = threading.Barrier(2, timeout=10)
        parse = search.parser.Parser.parse

        def parse_once_both_are_set(parser, text):
            both_set.wait()
            return parse(parser, text)

        results = {}

        def request(name):
            # The requesting account as the API has it: saved, with its ID.
            account = user_factory(name=name)
            account.user_id = account_ids[name]
            try:
                results[name] = _ids(
                    api.post_api.get_posts(
                        context_factory(
                            params={"query": "special:liked", "fields": "id"},
                            user=account,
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


_OWN_VOTES = {
    "special:liked": [1],
    "-special:liked": [4, 3, 2],
    "special:disliked": [2],
    "-special:disliked": [4, 3, 1],
}


@pytest.mark.parametrize("query", sorted(_OWN_VOTES))
def test_own_vote_searches_ignore_other_accounts_votes(
    user_factory, post_factory, context_factory, query
):
    # T-038-F001: the filter joined every vote and negated the match, so
    # other accounts' votes changed the requester's results.
    alice = user_factory(name="alice")
    bob = user_factory(name="bob")
    posts_by_id = {number: post_factory(id=number) for number in range(1, 5)}
    db.session.add_all([alice, bob] + list(posts_by_id.values()))
    db.session.flush()
    _voted(alice, posts_by_id[1], 1)
    _voted(alice, posts_by_id[2], -1)
    db.session.flush()

    def searched():
        params = {"query": query, "fields": "id"}
        listed = api.post_api.get_posts(
            context_factory(params=params, user=alice)
        )
        around = api.post_api.get_posts_around(
            context_factory(params=params, user=alice), {"post_id": 3}
        )
        return (
            listed["total"],
            _ids(listed),
            [(around[side] or {}).get("id") for side in ("prev", "next")],
        )

    expected = _OWN_VOTES[query]
    found = searched()
    assert found[:2] == (len(expected), expected)
    assert found[2] == [
        min((n for n in expected if n > 3), default=None),
        max((n for n in expected if n < 3), default=None),
    ]

    # Only another account's votes change: on every post, both ways.
    for number, score in ((1, 1), (2, 1), (3, -1), (4, 1)):
        _voted(bob, posts_by_id[number], score)
    db.session.flush()
    assert searched() == found


def test_an_accounts_own_vote_search_is_never_answered_for_another(
    user_factory, post_factory, context_factory
):
    # T-038-F002: the account's name can change hands, and the cache kept
    # the first account's results under it.
    alice = user_factory(name="alice")
    carol = user_factory(name="carol")
    first, second = post_factory(id=1), post_factory(id=2)
    db.session.add_all([alice, carol, first, second])
    db.session.flush()
    _voted(alice, first, 1)
    db.session.flush()

    def own_likes(user):
        return _ids(
            api.post_api.get_posts(
                context_factory(
                    params={"query": "special:liked", "fields": "id"},
                    user=user,
                )
            )
        )

    assert own_likes(alice) == [1]
    alice.name = "former alice"
    carol.name = "alice"
    _voted(carol, second, 1)
    db.session.flush()
    assert own_likes(carol) == [2]


def test_own_vote_search_matches_the_account_not_a_name_pattern(
    user_factory, post_factory, context_factory
):
    # T-038-F002: the name was matched as a pattern, in which "*" is a
    # wildcard; whether a name can hold one is left to the configuration.
    alice = user_factory(name="alice")
    wildcard = user_factory(name="a*")
    post = post_factory(id=1)
    db.session.add_all([alice, wildcard, post])
    db.session.flush()
    _voted(alice, post, 1)
    db.session.flush()

    found = api.post_api.get_posts(
        context_factory(
            params={"query": "special:liked", "fields": "id"}, user=wildcard
        )
    )
    assert _ids(found) == []
