"""Tag implications applied by the server to a post's tags (T-029)."""

import pytest

from szurubooru import db, model
from szurubooru.func import cache, posts, tags


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector({"tag_name_regex": r"^\S+$"})
    cache.purge()


@pytest.fixture
def category(tag_category_factory):
    made = tag_category_factory(name="general", default=True)
    db.session.add(made)
    db.session.flush()
    return made


@pytest.fixture
def make(tag_factory, category):
    def factory(*names):
        made = {}
        for name in names:
            aliases = name.split("|")
            made[aliases[0]] = tag_factory(names=aliases, category=category)
        db.session.add_all(made.values())
        db.session.flush()
        return made

    return factory


def names_of(post):
    return [tag.names[0].name for tag in post.tags]


def saved_post(post_factory, *with_tags):
    post = post_factory()
    post.tags = list(with_tags)
    db.session.add(post)
    db.session.flush()
    return post


def test_a_new_post_gets_every_tag_its_tags_imply(make):
    t = make("a", "b", "c", "d")
    t["a"].implications = [t["b"], t["c"]]
    t["b"].implications = [t["d"]]
    post = model.Post()

    created = posts.update_post_tags(post, ["a"])

    assert names_of(post) == ["a", "b", "c", "d"]
    assert created == []


def test_a_cycle_of_implications_ends(make):
    t = make("a", "b", "c")
    t["a"].implications = [t["b"]]
    t["b"].implications = [t["a"], t["c"]]
    t["c"].implications = [t["b"]]
    post = model.Post()

    posts.update_post_tags(post, ["a"])

    assert names_of(post) == ["a", "b", "c"]


def test_an_implied_tag_that_was_named_is_not_added_twice(make):
    t = make("a", "b|b_alias")
    t["a"].implications = [t["b"]]

    for named in (["a", "b"], ["b", "a"], ["a", "B_ALIAS"]):
        post = model.Post()
        posts.update_post_tags(post, named)
        assert sorted(names_of(post)) == ["a", "b"]


def test_a_new_tag_brings_no_implications_and_is_returned(make):
    t = make("a", "b")
    t["a"].implications = [t["b"]]
    post = model.Post()

    created = posts.update_post_tags(post, ["fresh", "a"])

    assert sorted(names_of(post)) == ["a", "b", "fresh"]
    assert [tag.names[0].name for tag in created] == ["fresh"]


def test_only_tags_the_post_did_not_have_bring_implications(
    make, post_factory
):
    t = make("a", "b", "x", "y")
    t["a"].implications = [t["b"]]
    t["x"].implications = [t["y"]]
    # b was implied by a once and then removed from the post.
    post = saved_post(post_factory, t["a"])

    posts.update_post_tags(post, ["a", "x"])

    assert sorted(names_of(post)) == ["a", "x", "y"]


def test_removing_a_tag_keeps_the_tags_it_implied(make, post_factory):
    t = make("a", "b")
    t["a"].implications = [t["b"]]
    post = saved_post(post_factory, t["a"], t["b"])

    posts.update_post_tags(post, ["b"])

    assert names_of(post) == ["b"]


def test_a_tag_added_again_brings_its_implications_again(make, post_factory):
    t = make("a", "b", "x")
    t["a"].implications = [t["b"]]
    post = saved_post(post_factory, t["x"])

    posts.update_post_tags(post, ["x", "a"])

    assert sorted(names_of(post)) == ["a", "b", "x"]


def test_implications_pass_through_a_tag_the_post_already_has(
    make, post_factory
):
    t = make("a", "b", "c")
    t["a"].implications = [t["b"]]
    t["b"].implications = [t["c"]]
    post = saved_post(post_factory, t["b"])

    posts.update_post_tags(post, ["b", "a"])

    assert sorted(names_of(post)) == ["a", "b", "c"]


def test_implied_tags_are_found_in_breadth_first_order(make):
    t = make("a", "b", "c", "d", "e")
    t["a"].implications = [t["b"], t["c"]]
    t["b"].implications = [t["d"]]
    t["c"].implications = [t["e"], t["d"]]

    found = tags.get_implied_tags([t["a"]])

    assert [tag.names[0].name for tag in found] == ["b", "c", "d", "e"]
    assert tags.get_implied_tags([]) == []


def test_a_tag_merge_keeps_its_current_behaviour(make, post_factory):
    # Merging tags moves posts from one tag to another without applying the
    # target's implications, as before T-029.
    t = make("source", "target", "implied")
    t["target"].implications = [t["implied"]]
    post = saved_post(post_factory, t["source"])

    tags.merge_tags(t["source"], t["target"])
    db.session.flush()
    db.session.refresh(post)

    assert names_of(post) == ["target"]
