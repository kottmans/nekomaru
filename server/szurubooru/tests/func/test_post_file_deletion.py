"""A deleted post's files go only once its deletion commits (T-010).

With delete_source_files on, deleting a post, or merging it into another,
used to delete its files while the database could still refuse the deletion
or roll it back, which left a post without its media. These tests commit for
real, in a schema of their own, and turn the option on. Savepoints are
covered as well: only the root commit deletes, and a savepoint that ends
without being released forgets only its own deletions.
"""

import logging
from unittest.mock import patch

import pytest
import sqlalchemy as sa

from szurubooru import db, model
from szurubooru.func import files, post_files, posts


@pytest.fixture
def sessions(tmpdir, config_injector, separate_schema_sessions):
    config_injector(
        {
            "data_dir": str(tmpdir.mkdir("data")),
            "data_url": "example.com",
            "thumbnails": {"post_width": 300, "post_height": 300},
            "secret": "test",
            "delete_source_files": True,
            "allow_broken_uploads": False,
        }
    )
    with patch("szurubooru.db.session", separate_schema_sessions):
        yield separate_schema_sessions


def _stored_post(post_factory, content=b"media"):
    post = post_factory()
    db.session.add(post)
    db.session.commit()
    files.save(posts.get_post_content_path(post), content)
    files.save(posts.get_post_thumbnail_path(post), b"thumbnail")
    return post


def _paths(post):
    return [
        posts.get_post_content_path(post),
        posts.get_post_thumbnail_path(post),
    ]


def _nothing_waits():
    """Nothing is left waiting with a transaction that has ended."""
    return not any(
        db.session.info.get(key)
        for key in (
            post_files._CHANGES,
            post_files._PENDING,
            post_files._TRANSACTIONS,
        )
    )


def _bump_version_elsewhere(sessions, post_id):
    """As if another request had edited the post since it was loaded."""
    other = sessions.session_factory()
    try:
        other.execute(
            sa.text("UPDATE post SET version = version + 1 WHERE id = :id"),
            {"id": post_id},
        )
        other.commit()
    finally:
        other.close()


def _version_in_database(sessions, post_id):
    other = sessions.session_factory()
    try:
        return other.execute(
            sa.text("SELECT version FROM post WHERE id = :id"),
            {"id": post_id},
        ).scalar()
    finally:
        other.close()


def test_the_files_go_when_the_deletion_commits(sessions, post_factory):
    post = _stored_post(post_factory)
    paths = _paths(post)
    posts.delete(post)
    db.session.flush()
    assert all(files.has(path) for path in paths)
    db.session.commit()
    assert not any(files.has(path) for path in paths)


def test_a_rolled_back_deletion_keeps_the_files(sessions, post_factory):
    post = _stored_post(post_factory)
    paths = _paths(post)
    posts.delete(post)
    db.session.flush()
    db.session.rollback()
    assert all(files.has(path) for path in paths)
    # A later commit of the same session does not delete them either.
    db.session.add(post_factory())
    db.session.commit()
    assert all(files.has(path) for path in paths)


def test_a_session_closed_without_committing_keeps_the_files(
    sessions, post_factory
):
    post = _stored_post(post_factory)
    post_id = post.post_id
    paths = _paths(post)
    posts.delete(post)
    db.session.flush()
    sessions.remove()
    assert all(files.has(path) for path in paths)
    db.session.add(post_factory())
    db.session.commit()
    assert all(files.has(path) for path in paths)
    assert posts.try_get_post_by_id(post_id) is not None


def test_a_stale_deletion_keeps_the_post_and_its_files(sessions, post_factory):
    post = _stored_post(post_factory)
    post_id = post.post_id
    paths = _paths(post)
    _bump_version_elsewhere(sessions, post_id)
    posts.delete(post)
    with pytest.raises(sa.orm.exc.StaleDataError):
        db.session.flush()
    db.session.rollback()
    assert _version_in_database(sessions, post_id) == 2
    assert all(files.has(path) for path in paths)


def test_a_merge_with_a_stale_source_keeps_the_source_files(
    sessions, post_factory, read_asset
):
    source = _stored_post(post_factory, read_asset("png.png"))
    target = _stored_post(post_factory)
    source_id = source.post_id
    paths = _paths(source)
    _bump_version_elsewhere(sessions, source_id)
    with pytest.raises(sa.orm.exc.StaleDataError):
        posts.merge_posts(source, target, True)
    db.session.rollback()
    assert _version_in_database(sessions, source_id) == 2
    assert all(files.has(path) for path in paths)


def test_a_merge_rolled_back_later_keeps_the_source_files(
    sessions, post_factory, read_asset
):
    # As when a statement after the merge fails, such as the unique checksum
    # index refusing the replaced content.
    source = _stored_post(post_factory, read_asset("png.png"))
    target = _stored_post(post_factory)
    source_id = source.post_id
    paths = _paths(source)
    posts.merge_posts(source, target, False)
    assert posts.try_get_post_by_id(source_id) is None
    db.session.rollback()
    assert posts.try_get_post_by_id(source_id) is not None
    assert all(files.has(path) for path in paths)


def test_a_committed_merge_deletes_the_source_files(sessions, post_factory):
    source = _stored_post(post_factory)
    target = _stored_post(post_factory)
    source_paths = _paths(source)
    target_paths = _paths(target)
    posts.merge_posts(source, target, False)
    db.session.commit()
    assert not any(files.has(path) for path in source_paths)
    assert all(files.has(path) for path in target_paths)


def test_the_files_stay_when_the_option_is_off(sessions, post_factory):
    post = _stored_post(post_factory)
    paths = _paths(post)
    with patch.dict(
        "szurubooru.config.config", {"delete_source_files": False}
    ):
        posts.delete(post)
        db.session.commit()
    assert all(files.has(path) for path in paths)


def test_a_file_that_cannot_be_deleted_does_not_fail_the_commit(
    sessions, post_factory, caplog
):
    post = _stored_post(post_factory)
    post_id = post.post_id
    posts.delete(post)
    with patch(
        "szurubooru.func.files.delete", side_effect=OSError("read-only")
    ), caplog.at_level(logging.WARNING, logger="szurubooru.func.posts"):
        db.session.commit()
    assert posts.try_get_post_by_id(post_id) is None
    assert "read-only" in caplog.text


def test_a_savepoint_closed_while_active_keeps_the_files(
    sessions, post_factory
):
    # Closing an active savepoint rolls its statements back without a
    # rollback event; the post stays, so its files must stay too.
    post = _stored_post(post_factory)
    post_id = post.post_id
    paths = _paths(post)
    savepoint = db.session.begin_nested()
    posts.delete(post)
    db.session.flush()
    savepoint.close()
    db.session.commit()
    assert _nothing_waits()
    assert posts.try_get_post_by_id(post_id) is not None
    assert all(files.has(path) for path in paths)


def test_a_savepoint_rolled_back_keeps_only_its_own_files(
    sessions, post_factory
):
    kept = _stored_post(post_factory)
    deleted = _stored_post(post_factory)
    kept_id = kept.post_id
    kept_paths = _paths(kept)
    deleted_paths = _paths(deleted)
    posts.delete(deleted)
    db.session.flush()
    savepoint = db.session.begin_nested()
    posts.delete(kept)
    db.session.flush()
    savepoint.rollback()
    db.session.commit()
    assert _nothing_waits()
    assert posts.try_get_post_by_id(kept_id) is not None
    assert all(files.has(path) for path in kept_paths)
    # The deletion made before the savepoint committed, and its files go.
    assert not any(files.has(path) for path in deleted_paths)


def test_a_savepoint_left_by_an_error_keeps_the_files(sessions, post_factory):
    post = _stored_post(post_factory)
    post_id = post.post_id
    paths = _paths(post)
    with pytest.raises(RuntimeError):
        with db.session.begin_nested():
            posts.delete(post)
            db.session.flush()
            raise RuntimeError("a later step failed")
    db.session.commit()
    assert _nothing_waits()
    assert posts.try_get_post_by_id(post_id) is not None
    assert all(files.has(path) for path in paths)


def test_a_released_savepoint_deletes_only_when_the_root_commits(
    sessions, post_factory
):
    post = _stored_post(post_factory)
    paths = _paths(post)
    with db.session.begin_nested():
        posts.delete(post)
    assert all(files.has(path) for path in paths)
    db.session.commit()
    assert _nothing_waits()
    assert not any(files.has(path) for path in paths)


def test_a_released_savepoint_inside_a_closed_one_keeps_the_files(
    sessions, post_factory
):
    post = _stored_post(post_factory)
    post_id = post.post_id
    paths = _paths(post)
    outer = db.session.begin_nested()
    with db.session.begin_nested():
        posts.delete(post)
    outer.close()
    db.session.commit()
    assert _nothing_waits()
    assert posts.try_get_post_by_id(post_id) is not None
    assert all(files.has(path) for path in paths)


def test_a_released_savepoint_then_a_root_rollback_keeps_the_files(
    sessions, post_factory
):
    post = _stored_post(post_factory)
    post_id = post.post_id
    paths = _paths(post)
    with db.session.begin_nested():
        posts.delete(post)
    db.session.rollback()
    db.session.add(post_factory())
    db.session.commit()
    assert _nothing_waits()
    assert posts.try_get_post_by_id(post_id) is not None
    assert all(files.has(path) for path in paths)


def test_a_session_removed_inside_a_savepoint_keeps_the_files(
    sessions, post_factory
):
    post = _stored_post(post_factory)
    post_id = post.post_id
    paths = _paths(post)
    db.session.begin_nested()
    posts.delete(post)
    db.session.flush()
    sessions.remove()
    db.session.add(post_factory())
    db.session.commit()
    assert posts.try_get_post_by_id(post_id) is not None
    assert all(files.has(path) for path in paths)


@pytest.mark.parametrize("mode", ["conditional_savepoint", "create_savepoint"])
def test_a_joined_sessions_deletion_waits_for_its_callers_transaction(
    sessions, post_factory, mode
):
    # T-034-F002: the joined session's commit commits nothing yet, and the
    # caller rolls back.
    post = _stored_post(post_factory)
    post_id = post.post_id
    paths = _paths(post)
    with sessions.get_bind().connect() as connection:
        outer = connection.begin()
        joined = sa.orm.Session(bind=connection, join_transaction_mode=mode)
        with patch("szurubooru.db.session", joined):
            posts.delete(joined.get(model.Post, post_id))
            joined.commit()
        joined.close()
        outer.rollback()
    assert posts.try_get_post_by_id(post_id) is not None
    assert all(files.has(path) for path in paths)
