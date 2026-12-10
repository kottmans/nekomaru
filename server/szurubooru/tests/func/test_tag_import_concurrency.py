"""Tag import against a concurrent change of the default category (T-020)."""

import threading
import time
from unittest.mock import patch

import pytest
import sqlalchemy as sa

from szurubooru import api, db, model, rest
from szurubooru.func import cache, tag_import, tags


@pytest.fixture(autouse=True)
def session(query_logger, postgresql_db):
    """Real transactions on real connections, as in the snapshot isolation
    tests: this replaces the suite's single transacted session."""
    db.session = postgresql_db.session
    postgresql_db.create_table(*model.Base.metadata.sorted_tables)
    try:
        yield postgresql_db.session
    finally:
        postgresql_db.reset_db()


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector(
        {
            "privileges": {
                "tags:edit:category": model.User.RANK_POWER,
                "tag_categories:set_default": model.User.RANK_POWER,
            },
            "tag_name_regex": r"^\S+$",
            "url_import": {"tags": True},
        }
    )
    cache.purge()


@pytest.fixture(autouse=True)
def no_webhooks():
    with patch("szurubooru.func.snapshots._post_to_webhooks"):
        yield


def _setup(tag_category_factory, tag_factory, user_factory):
    general = tag_category_factory(name="general", default=True)
    misc = tag_category_factory(name="misc")
    artist = tag_category_factory(name="artist")
    db.session.add_all([general, misc, artist])
    db.session.flush()
    tag = tag_factory(names=["some_artist"], category=general)
    user = user_factory(rank=model.User.RANK_POWER)
    db.session.add_all([tag, user])
    db.session.commit()
    return tag, user


def _other_session():
    """A session on its own connection, so it is a separate transaction."""
    return sa.orm.Session(bind=db.session.get_bind().engine)


def _category(tag_id):
    other = _other_session()
    try:
        return (
            other.query(model.TagCategory.name)
            .join(
                model.Tag,
                model.Tag.category_id == model.TagCategory.tag_category_id,
            )
            .filter(model.Tag.tag_id == tag_id)
            .scalar()
        )
    finally:
        other.close()


def test_a_default_changed_during_the_import_is_respected(
    tag_category_factory, tag_factory, user_factory
):
    tag, user = _setup(tag_category_factory, tag_factory, user_factory)
    tag_id = tag.tag_id

    # Another transaction makes "misc" the default and has not committed.
    other = _other_session()
    result = {}
    worker = None
    try:
        old = (
            other.query(model.TagCategory)
            .filter(model.TagCategory.default)
            .with_for_update()
            .one()
        )
        old.default = False
        other.query(model.TagCategory).filter(
            model.TagCategory.name == "misc"
        ).one().default = True
        other.flush()

        def run_import():
            plan = tag_import.plan(["some_artist"], {"some_artist": "artist"})
            result["report"] = tag_import.apply(plan, [tag], [], user)
            db.session.commit()

        worker = threading.Thread(target=run_import, daemon=True)
        worker.start()
        time.sleep(0.5)
        assert worker.is_alive(), "the import should wait for the change"
        other.commit()
    finally:
        other.rollback()
        other.close()
    worker.join(10)
    assert not worker.is_alive()

    # "general" is no longer the default, so the tag is in another category
    # and must not move.
    assert _category(tag_id) == "general"
    assert result["report"]["categorized"] == []
    assert result["report"]["leftInDefault"] == []


def test_a_default_change_waits_for_an_import_in_progress(
    tag_category_factory, tag_factory, user_factory
):
    tag, user = _setup(tag_category_factory, tag_factory, user_factory)
    tag_id = tag.tag_id

    plan = tag_import.plan(["some_artist"], {"some_artist": "artist"})
    report = tag_import.apply(plan, [tag], [], user)
    assert report["categorized"] == ["some_artist"]

    done = threading.Event()

    def change_default():
        other = _other_session()
        try:
            old = (
                other.query(model.TagCategory)
                .filter(model.TagCategory.default)
                .with_for_update()
                .one()
            )
            old.default = False
            other.query(model.TagCategory).filter(
                model.TagCategory.name == "misc"
            ).one().default = True
            other.commit()
            done.set()
        finally:
            other.rollback()
            other.close()

    worker = threading.Thread(target=change_default, daemon=True)
    worker.start()
    try:
        time.sleep(0.5)
        assert not done.is_set(), "the default change should wait"
    finally:
        db.session.commit()
    worker.join(10)
    assert done.is_set()
    assert _category(tag_id) == "artist"


@pytest.fixture
def per_thread_sessions(session):
    """db.session as in production: each thread its own session, so each
    thread below is its own transaction on its own connection."""
    engine = session.get_bind().engine
    scoped = sa.orm.scoped_session(sa.orm.sessionmaker(bind=engine))
    db.session = scoped
    try:
        yield scoped
    finally:
        scoped.remove()
        db.session = session


def _in_thread(target, failures):
    def run():
        try:
            target()
        except Exception as ex:  # reported by the test, not swallowed
            failures.append(ex)
            db.session.rollback()
        finally:
            db.session.remove()

    return threading.Thread(target=run, daemon=True)


def _import_a_new_tag(name, user_id, before_import):
    """Add a tag in the default category, as the post handlers do before
    tag import, then import it with the artist type."""
    tag = tags.create_tag([name], "general", [], [])
    db.session.add(tag)
    # Inserting the tag takes the foreign-key check's lock on its category.
    db.session.flush()
    before_import()
    user = db.session.get(model.User, user_id)
    plan = tag_import.plan([name], {name: "artist"})
    report = tag_import.apply(plan, [tag], [tag], user)
    db.session.commit()
    return report


def test_two_imports_that_add_tags_both_complete(
    tag_category_factory, tag_factory, user_factory, per_thread_sessions
):
    _, user = _setup(tag_category_factory, tag_factory, user_factory)
    user_id = user.user_id
    per_thread_sessions.remove()
    both_added = threading.Barrier(2, timeout=10)
    failures = []
    workers = [
        _in_thread(
            lambda name=name: _import_a_new_tag(
                name, user_id, both_added.wait
            ),
            failures,
        )
        for name in ("first_artist", "second_artist")
    ]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(20)

    assert not any(worker.is_alive() for worker in workers)
    assert failures == []
    for name in ("first_artist", "second_artist"):
        tag_id = (
            db.session.query(model.TagName.tag_id)
            .filter(model.TagName.name == name)
            .scalar()
        )
        assert _category(tag_id) == "artist"


def test_a_default_change_and_an_import_that_added_a_tag_both_complete(
    tag_category_factory, tag_factory, user_factory, per_thread_sessions
):
    _, user = _setup(tag_category_factory, tag_factory, user_factory)
    user_id = user.user_id
    per_thread_sessions.remove()
    added = threading.Event()
    changing = threading.Event()
    failures = []

    def import_after_the_change_starts():
        added.set()
        changing.wait(10)
        # Let the change take what it locks first.
        time.sleep(0.3)

    def change_default():
        added.wait(10)
        ctx = rest.Context(
            env={"HTTP_ORIGIN": "http://example.com"},
            method=None,
            url=None,
            headers={},
            params={},
            files={},
        )
        ctx.session = db.session
        ctx.user = db.session.get(model.User, user_id)
        changing.set()
        api.tag_category_api.set_tag_category_as_default(
            ctx, {"category_name": "misc"}
        )

    workers = [
        _in_thread(
            lambda: _import_a_new_tag(
                "new_artist", user_id, import_after_the_change_starts
            ),
            failures,
        ),
        _in_thread(change_default, failures),
    ]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(20)

    assert not any(worker.is_alive() for worker in workers)
    assert failures == []
    default = (
        db.session.query(model.TagCategory.name)
        .filter(model.TagCategory.default)
        .scalar()
    )
    assert default == "misc"
    tag_id = (
        db.session.query(model.TagName.tag_id)
        .filter(model.TagName.name == "new_artist")
        .scalar()
    )
    assert _category(tag_id) == "artist"
