"""A post's changed files get names of their own (T-034).

An edit's new content, custom thumbnail and generated thumbnail used to be
written over the post's files when the change was flushed, so a later step
that rejected the edit left the old row naming the new bytes. Now each change
writes a new version under a random token kept in the row: nothing serves it
before the row commits, the old version goes after the commit, and the new
one goes if the change does not commit. These tests commit for real, in a
schema of their own: when the session cannot tell how its transaction
ended, the database's record of it decides.
"""

import contextlib
import io
import logging
import os
import threading
from unittest.mock import patch

import pytest
import sqlalchemy as sa

from szurubooru import api, db, model
from szurubooru.func import files, post_files, posts, util


@pytest.fixture
def data_dir(tmpdir, config_injector, separate_schema_sessions):
    data = tmpdir.mkdir("data")
    config_injector(
        {
            "data_dir": str(data),
            "data_url": "example.com",
            "thumbnails": {"post_width": 300, "post_height": 300},
            "secret": "test",
            "delete_source_files": False,
            "allow_broken_uploads": False,
            "tag_name_regex": "^[^\\s%+#/]+$",
            "privileges": {
                "posts:edit:tags": model.User.RANK_REGULAR,
                "posts:edit:content": model.User.RANK_REGULAR,
                "posts:edit:safety": model.User.RANK_REGULAR,
                "posts:edit:thumbnail": model.User.RANK_REGULAR,
                "tags:create": model.User.RANK_REGULAR,
                "uploads:use_downloader": model.User.RANK_REGULAR,
            },
        }
    )
    with patch("szurubooru.db.session", separate_schema_sessions):
        yield str(data)


def _stored(data_dir):
    """Every file under the data directory, by path, with its bytes."""
    result = {}
    for root, _dirs, names in os.walk(data_dir):
        for name in names:
            path = os.path.join(root, name)
            with open(path, "rb") as handle:
                result[os.path.relpath(path, data_dir)] = handle.read()
    return result


def _named(post):
    """The files a post's row names, as they are on disk now."""
    paths = [
        posts.get_post_content_path(post),
        posts.get_post_thumbnail_path(post),
        posts.get_post_thumbnail_backup_path(post),
    ]
    return {path: files.get(path) for path in paths if files.has(path)}


def _unnamed(data_dir):
    """Files no committed row names: none is left once a change ends."""
    other = db.session.session_factory()
    try:
        named = set()
        for post in other.query(model.Post).all():
            named.update(_named(post))
    finally:
        other.close()
    return sorted(set(_stored(data_dir)) - named)


def _png(color):
    """A PNG of its own colour: another file of the same type."""
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (32, 32), color).save(buffer, "PNG")
    return buffer.getvalue()


def _post_with_files(post_factory, read_asset, thumbnail=None):
    post = post_factory()
    db.session.add(post)
    posts.update_post_content(post, read_asset("png.png"))
    if thumbnail:
        posts.update_post_thumbnail(post, read_asset(thumbnail))
    db.session.commit()
    return post


def test_a_rolled_back_edit_leaves_every_file_as_it_was(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    checksum = post.checksum
    before = _stored(data_dir)
    posts.update_post_content(post, _png("red"))
    posts.update_post_thumbnail(post, read_asset("gif.gif"))
    db.session.flush()
    # The new version is written beside the old one, which is untouched.
    assert {p: b for p, b in _stored(data_dir).items() if p in before} == (
        before
    )

    db.session.rollback()

    assert _stored(data_dir) == before
    assert posts.get_post_by_id(post.post_id).checksum == checksum


def test_an_edit_rejected_by_a_later_step_keeps_the_files(
    data_dir,
    post_factory,
    user_factory,
    tag_factory,
    read_asset,
    context_factory,
):
    user = user_factory(rank=model.User.RANK_REGULAR)
    db.session.add_all([user, tag_factory(names=["existing_tag"])])
    post = _post_with_files(post_factory, read_asset)
    checksum = post.checksum
    before = _stored(data_dir)
    ctx = context_factory(
        params={
            "version": post.version,
            "tags": ["existing_tag"],
            "safety": "not a safety",
        },
        files={"content": _png("red")},
        user=user,
    )
    ctx.session = db.session

    # The tags step flushes the new content; the safety step then fails.
    with pytest.raises(posts.InvalidPostSafetyError):
        api.post_api.update_post(ctx, {"post_id": post.post_id})
    db.session.rollback()

    assert _stored(data_dir) == before
    assert posts.get_post_by_id(post.post_id).checksum == checksum


def test_nothing_serves_an_edit_before_it_commits(
    data_dir, post_factory, read_asset
):
    # T-034-F004: a reader of the committed row gets the committed files.
    post = _post_with_files(post_factory, read_asset)
    post_id = post.post_id
    posts.update_post_content(post, _png("red"))
    db.session.flush()

    other = db.session.session_factory()
    try:
        committed = other.get(model.Post, post_id)
        assert files.get(posts.get_post_content_path(committed)) == (
            read_asset("png.png")
        )
        # The new files exist only under names no committed row has.
        new_name = posts.get_post_content_path(post)
        assert new_name != posts.get_post_content_path(committed)
        assert post.file_token and post.file_token in new_name
    finally:
        other.close()
    db.session.rollback()


def test_a_committed_edit_has_new_names_and_the_old_files_go(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    old = set(_named(post))
    assert len(old) == 3

    posts.update_post_content(post, _png("red"))
    db.session.commit()

    named = _named(post)
    assert not old & set(named)
    assert named[posts.get_post_content_path(post)] == _png("red")
    # The custom thumbnail goes on with the post's new version.
    assert named[posts.get_post_thumbnail_backup_path(post)] == read_asset(
        "jpeg.jpg"
    )
    assert named[posts.get_post_thumbnail_path(post)] == (
        posts._thumbnail_of(read_asset("jpeg.jpg"))
    )
    assert not any(files.has(path) for path in old)
    assert _unnamed(data_dir) == []


def test_a_thumbnail_change_keeps_the_content_under_the_new_version(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    content = files.get(posts.get_post_content_path(post))

    posts.update_post_thumbnail(post, None)
    db.session.commit()

    named = _named(post)
    assert named[posts.get_post_content_path(post)] == content
    assert posts.get_post_thumbnail_backup_path(post) not in named
    assert named[posts.get_post_thumbnail_path(post)] == (
        posts._thumbnail_of(content)
    )
    assert _unnamed(data_dir) == []


def test_two_changes_in_one_transaction_leave_only_the_last(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    posts.update_post_content(post, _png("red"))
    db.session.flush()
    # A later flush of the same transaction removes the custom thumbnail:
    # the generated one comes from the new content.
    posts.update_post_thumbnail(post, None)
    db.session.commit()

    named = _named(post)
    assert named[posts.get_post_content_path(post)] == _png("red")
    assert named[posts.get_post_thumbnail_path(post)] == (
        posts._thumbnail_of(_png("red"))
    )
    assert _unnamed(data_dir) == []


def test_an_edit_in_a_savepoint_closed_or_rolled_back_keeps_the_files(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    before = _stored(data_dir)
    for end in ("close", "rollback"):
        savepoint = db.session.begin_nested()
        posts.update_post_content(post, _png("red"))
        posts.update_post_thumbnail(post, None)
        db.session.flush()
        getattr(savepoint, end)()
        db.session.commit()
        assert _stored(data_dir) == before, end


def test_an_edit_in_a_released_savepoint_waits_for_the_outer_commit(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset)
    old = posts.get_post_content_path(post)
    with db.session.begin_nested():
        posts.update_post_content(post, _png("red"))
    assert files.get(old) == read_asset("png.png")

    db.session.commit()

    assert files.get(posts.get_post_content_path(post)) == _png("red")
    assert not files.has(old)
    assert _unnamed(data_dir) == []


def test_an_abandoned_savepoint_leaves_no_files(
    data_dir, post_factory, read_asset
):
    # Closing a savepoint while one begun inside it is active leaves the
    # inner one without an end of its own.
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    before = _stored(data_dir)
    outer = db.session.begin_nested()
    db.session.begin_nested()
    posts.update_post_content(post, _png("red"))
    db.session.flush()
    outer.close()
    db.session.commit()

    assert _stored(data_dir) == before


def test_an_abandoned_savepoint_gives_nothing_to_a_later_edit(
    data_dir, post_factory, read_asset
):
    # T-034-F003: the same post object, not expired by the caller, edited
    # again after the savepoint around the abandoned one closed.
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    checksum = post.checksum
    original = files.get(posts.get_post_content_path(post))
    outer = db.session.begin_nested()
    db.session.begin_nested()
    posts.update_post_content(post, _png("red"))
    db.session.flush()
    outer.close()
    posts.update_post_thumbnail(post, None)
    db.session.commit()

    stored = posts.get_post_by_id(post.post_id)
    assert stored.checksum == checksum
    assert files.get(posts.get_post_content_path(stored)) == original
    assert files.get(posts.get_post_thumbnail_path(stored)) == (
        posts._thumbnail_of(original)
    )
    assert _unnamed(data_dir) == []


def _commit_unheard():
    """Commit, with the database's answer lost on its way back."""
    engine = db.session.get_bind()
    real = engine.dialect.do_commit

    def committed_then_lost(dbapi_connection):
        real(dbapi_connection)
        raise sa.exc.OperationalError(
            "COMMIT", {}, Exception("connection lost")
        )

    with patch.object(
        engine.dialect, "do_commit", side_effect=committed_then_lost
    ):
        with pytest.raises(sa.exc.OperationalError):
            db.session.commit()
    db.session.rollback()


def test_a_commit_whose_answer_was_lost_keeps_the_committed_files(
    data_dir, post_factory, read_asset
):
    # T-034-F002: the session did not hear of the commit; the database's
    # record of the transaction decides.
    post = _post_with_files(post_factory, read_asset)
    post_id = post.post_id
    old = set(_named(post))
    posts.update_post_content(post, _png("red"))

    _commit_unheard()

    stored = posts.get_post_by_id(post_id)
    assert stored.file_token
    assert files.get(posts.get_post_content_path(stored)) == _png("red")
    assert not any(files.has(path) for path in old)
    assert _unnamed(data_dir) == []


def test_an_outcome_that_cannot_be_read_keeps_both_versions(
    data_dir, post_factory, read_asset, caplog
):
    post = _post_with_files(post_factory, read_asset)
    post_id = post.post_id
    old = dict(_named(post))
    posts.update_post_content(post, _png("red"))

    with patch.object(
        post_files, "_transaction_status", side_effect=OSError("unreachable")
    ), caplog.at_level(logging.WARNING, logger="szurubooru.func.post_files"):
        _commit_unheard()

    assert "unreachable" in caplog.text
    assert "both versions are kept" in caplog.text
    stored = posts.get_post_by_id(post_id)
    assert files.get(posts.get_post_content_path(stored)) == _png("red")
    assert all(files.get(path) == data for path, data in old.items())


def test_a_commit_still_under_way_keeps_both_versions(
    data_dir, post_factory, read_asset, caplog
):
    # T-034-F002: the answer is lost before the commit lands. Others still
    # read the old row then, though the commit goes through afterwards.
    post = _post_with_files(post_factory, read_asset)
    post_id = post.post_id
    old = dict(_named(post))
    posts.update_post_content(post, _png("red"))
    db.session.flush()
    engine = db.session.get_bind()
    # An idle connection older than the session's: the pool hands it out
    # first, so the outcome is read beside the transaction, not in it.
    with engine.connect():
        pass
    held = []
    real_rollback = engine.dialect.do_rollback

    def lost_before_it_lands(connection):
        held.append(getattr(connection, "dbapi_connection", connection))
        raise sa.exc.OperationalError(
            "COMMIT", {}, Exception("connection lost")
        )

    def not_the_held_one(connection):
        if getattr(connection, "dbapi_connection", connection) not in held:
            real_rollback(connection)

    with patch.object(
        engine.dialect, "do_commit", side_effect=lost_before_it_lands
    ), patch.object(
        engine.dialect, "do_rollback", side_effect=not_the_held_one
    ), caplog.at_level(
        logging.WARNING, logger="szurubooru.func.post_files"
    ):
        with pytest.raises(sa.exc.OperationalError):
            db.session.commit()
        db.session.rollback()
    assert all(files.get(path) == data for path, data in old.items())

    held[0].commit()

    stored = posts.get_post_by_id(post_id)
    assert stored.file_token
    assert files.get(posts.get_post_content_path(stored)) == _png("red")
    assert files.get(posts.get_post_thumbnail_path(stored)) == (
        posts._thumbnail_of(_png("red"))
    )
    assert "in progress" in caplog.text


@pytest.mark.parametrize("ending", ["rollback", "commit"])
@pytest.mark.parametrize("mode", ["conditional_savepoint", "create_savepoint"])
def test_a_joined_session_waits_for_its_callers_transaction(
    data_dir, post_factory, read_asset, caplog, mode, ending
):
    # T-034-F002: the commit of a session joined to a transaction its caller
    # owns commits nothing yet; the caller can still roll it back.
    post = _post_with_files(post_factory, read_asset)
    post_id = post.post_id
    old = dict(_named(post))
    db.session.remove()
    with db.session.get_bind().connect() as connection:
        outer = connection.begin()
        joined = sa.orm.Session(
            bind=connection, autoflush=False, join_transaction_mode=mode
        )
        with patch("szurubooru.db.session", joined), caplog.at_level(
            logging.WARNING, logger="szurubooru.func.post_files"
        ):
            edited = posts.get_post_by_id(post_id)
            posts.update_post_content(edited, _png("red"))
            new = posts.get_post_content_path(edited)
            joined.commit()
        joined.close()
        getattr(outer, ending)()

    stored = posts.get_post_by_id(post_id)
    if ending == "rollback":
        assert stored.file_token is None
        assert _named(stored) == old
    else:
        assert posts.get_post_content_path(stored) == new
        assert files.get(new) == _png("red")
    assert "in progress" in caplog.text


@pytest.mark.parametrize("ending", ["rollback", "commit"])
@pytest.mark.parametrize("mode", ["conditional_savepoint", "create_savepoint"])
def test_a_joined_root_closed_over_a_savepoint_waits_for_its_caller(
    data_dir, post_factory, read_asset, caplog, mode, ending
):
    # T-034-F002, round 6: the savepoint gets no end of its own, and closing
    # a joined session's root sends nothing for the caller's transaction,
    # which can still commit the savepoint's change.
    post = _post_with_files(post_factory, read_asset)
    post_id = post.post_id
    original = read_asset("png.png")
    db.session.remove()
    with db.session.get_bind().connect() as connection:
        outer = connection.begin()
        joined = sa.orm.Session(
            bind=connection, autoflush=False, join_transaction_mode=mode
        )
        with patch("szurubooru.db.session", joined), caplog.at_level(
            logging.WARNING, logger="szurubooru.func.post_files"
        ):
            edited = posts.get_post_by_id(post_id)
            joined.begin_nested()
            posts.update_post_content(edited, _png("red"))
            joined.flush()
            joined.get_transaction().close()
        joined.close()
        getattr(outer, ending)()

    stored = posts.get_post_by_id(post_id)
    content = _png("red") if stored.file_token else original
    named = _named(stored)
    assert named[posts.get_post_content_path(stored)] == content
    assert named[posts.get_post_thumbnail_path(stored)] == (
        posts._thumbnail_of(content)
    )
    # Only rollback_only leaves the savepoint to the caller; a savepoint of
    # the session's own is rolled back with its root.
    changed = ending == "commit" and mode == "conditional_savepoint"
    assert bool(stored.file_token) == changed
    assert "ended with their transaction" in caplog.text


def test_a_root_closed_over_a_savepoint_leaves_the_files_as_they_were(
    data_dir, post_factory, read_asset
):
    # Closing a root bound to the engine rolls its transaction back, and the
    # database's record says so.
    post = _post_with_files(post_factory, read_asset)
    before = _stored(data_dir)
    db.session.begin_nested()
    posts.update_post_content(post, _png("red"))
    db.session.flush()
    db.session().get_transaction().close()
    db.session.commit()

    assert _stored(data_dir) == before
    assert posts.get_post_by_id(post.post_id).file_token is None


@pytest.mark.parametrize(
    "end", ["close", "rollback", "transaction", "closed transaction"]
)
def test_a_change_abandoned_before_its_flush_gives_nothing_to_a_later_edit(
    data_dir, post_factory, read_asset, end
):
    # T-034-F003: nothing was flushed, so no file was written; the change
    # waited on the post object itself.
    post = _post_with_files(post_factory, read_asset)
    if end == "transaction":
        posts.update_post_thumbnail(post, read_asset("jpeg.jpg"))
        db.session.rollback()
    elif end == "closed transaction":
        posts.update_post_thumbnail(post, read_asset("jpeg.jpg"))
        db.session().get_transaction().close()
    else:
        savepoint = db.session.begin_nested()
        posts.update_post_thumbnail(post, read_asset("jpeg.jpg"))
        getattr(savepoint, end)()

    posts.update_post_content(post, _png("red"))
    db.session.commit()

    stored = posts.get_post_by_id(post.post_id)
    named = _named(stored)
    assert named[posts.get_post_content_path(stored)] == _png("red")
    assert posts.get_post_thumbnail_backup_path(stored) not in named
    assert named[posts.get_post_thumbnail_path(stored)] == (
        posts._thumbnail_of(_png("red"))
    )
    assert _unnamed(data_dir) == []


@pytest.mark.parametrize("later", ["nothing", "an edit"])
@pytest.mark.parametrize("flushed", [False, True])
def test_a_closed_transaction_leaves_the_post_as_the_database_has_it(
    data_dir, post_factory, read_asset, flushed, later
):
    # T-034-F003, round 5: closing the outermost transaction, unlike a
    # rollback, leaves the session's objects as they were, with a version
    # the database never kept.
    post = _post_with_files(post_factory, read_asset)
    original = read_asset("png.png")
    before = _stored(data_dir)
    posts.update_post_thumbnail(post, _png("red"))
    if flushed:
        db.session.flush()
    db.session().get_transaction().close()
    if later == "an edit":
        posts.update_post_thumbnail(post, _png("blue"))
    db.session.commit()

    stored = posts.get_post_by_id(post.post_id)
    named = _named(stored)
    assert named[posts.get_post_content_path(stored)] == original
    if later == "nothing":
        assert stored.file_token is None
        assert _stored(data_dir) == before
    else:
        assert named[posts.get_post_thumbnail_backup_path(stored)] == (
            _png("blue")
        )
        assert named[posts.get_post_thumbnail_path(stored)] == (
            posts._thumbnail_of(_png("blue"))
        )
        assert _unnamed(data_dir) == []


@contextlib.contextmanager
def _savepoint_end_failing(statement, failure):
    """Make each "RELEASE" or "ROLLBACK TO" savepoint statement fail: before
    the database gets it ("unsent"), once the database answered it but before
    the driver returns ("lost"), or once the driver returned but before the
    session hears of it ("unheard")."""
    dialect = db.session.get_bind().dialect
    sql = statement + " SAVEPOINT"
    if failure == "unheard":
        name = {
            "RELEASE": "do_release_savepoint",
            "ROLLBACK TO": "do_rollback_to_savepoint",
        }[statement]
        real = getattr(dialect, name)

        def answered_then_failed(connection, savepoint):
            real(connection, savepoint)
            raise sa.exc.OperationalError(sql, {}, Exception("unheard"))

        with patch.object(dialect, name, side_effect=answered_then_failed):
            yield
        return
    error = dialect.loaded_dbapi.OperationalError

    def failing(real):
        def execute(cursor, text, *args):
            if not text.startswith(sql):
                return real(cursor, text, *args)
            if failure == "unsent":
                raise error("never sent")
            real(cursor, text, *args)
            raise error("answer lost")

        return execute

    with patch.object(
        dialect, "do_execute", side_effect=failing(dialect.do_execute)
    ), patch.object(
        dialect,
        "do_execute_no_params",
        side_effect=failing(dialect.do_execute_no_params),
    ):
        yield


@pytest.mark.parametrize("ending", ["commit", "rollback"])
@pytest.mark.parametrize("failure", ["unsent", "lost", "unheard"])
@pytest.mark.parametrize("statement", ["RELEASE", "ROLLBACK TO"])
def test_a_savepoint_end_the_session_did_not_hear_keeps_the_named_files(
    data_dir, post_factory, read_asset, caplog, statement, failure, ending
):
    # T-034-F002, round 5: after a failed release or rollback the session
    # sends neither again, while the database may have released the
    # savepoint, rolled it back, or still hold it. Its transaction can then
    # still commit the change.
    post = _post_with_files(post_factory, read_asset)
    post_id = post.post_id
    original = read_asset("png.png")
    old = dict(_named(post))
    savepoint = db.session.begin_nested()
    posts.update_post_content(post, _png("red"))
    db.session.flush()
    with _savepoint_end_failing(statement, failure), caplog.at_level(
        logging.WARNING, logger="szurubooru.func.post_files"
    ):
        with pytest.raises(sa.exc.OperationalError):
            if statement == "RELEASE":
                savepoint.commit()
            else:
                savepoint.rollback()
        if statement == "RELEASE":
            savepoint.rollback()
        getattr(db.session, ending)()
    db.session.remove()

    stored = posts.get_post_by_id(post_id)
    changed = ending == "commit" and (
        statement == "RELEASE" or failure == "unsent"
    )
    assert (stored.file_token is not None) == changed
    content = _png("red") if changed else original
    named = _named(stored)
    assert named[posts.get_post_content_path(stored)] == content
    assert named[posts.get_post_thumbnail_path(stored)] == (
        posts._thumbnail_of(content)
    )
    if ending == "rollback" or failure == "unheard":
        assert _unnamed(data_dir) == []
    else:
        assert "did not answer" in caplog.text
        assert all(files.get(path) == data for path, data in old.items())


def test_an_earlier_savepoints_answer_is_not_taken_for_a_later_ones(
    data_dir, post_factory, read_asset
):
    # A connection's info outlives each Connection on it, while savepoint
    # names start again with each Connection.
    post = _post_with_files(post_factory, read_asset)
    original = read_asset("png.png")
    db.session.connection().info[post_files._ANSWERS] = {
        "sa_savepoint_%d" % number: "released" for number in range(1, 9)
    }
    savepoint = db.session.begin_nested()
    posts.update_post_content(post, _png("red"))
    db.session.flush()
    with _savepoint_end_failing("ROLLBACK TO", "lost"):
        with pytest.raises(sa.exc.OperationalError):
            savepoint.rollback()
    db.session.commit()

    stored = posts.get_post_by_id(post.post_id)
    assert stored.file_token is None
    assert _named(stored)[posts.get_post_content_path(stored)] == original


def test_a_failed_sync_removes_the_file_it_created(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset)
    before = _stored(data_dir)
    posts.update_post_content(post, _png("red"))
    real = post_files._sync_directory
    calls = []

    def first_sync_fails(directory):
        calls.append(directory)
        if len(calls) == 1:
            raise OSError("sync failed")
        real(directory)

    with patch.object(
        post_files, "_sync_directory", side_effect=first_sync_fails
    ):
        with pytest.raises(OSError):
            db.session.flush()
    db.session.rollback()

    assert calls
    assert _stored(data_dir) == before


def test_an_edit_waits_for_an_edit_of_the_same_post_before_it(
    data_dir, post_factory, read_asset
):
    # T-034-F001: the second edit read the post before the first committed;
    # once it gets the row it is refused, and its files go.
    post = _post_with_files(post_factory, read_asset)
    post_id = post.post_id
    db.session.remove()
    first_writing, go_on = threading.Event(), threading.Event()
    real = post_files.write_new
    outcomes = {}

    def slow_for_the_first(path, content):
        if threading.current_thread().name == "first":
            first_writing.set()
            go_on.wait(10)
        real(path, content)

    def edit(content):
        name = threading.current_thread().name
        try:
            posts.update_post_content(posts.get_post_by_id(post_id), content)
            db.session.commit()
            outcomes[name] = "committed"
        except Exception as ex:
            db.session.rollback()
            outcomes[name] = type(ex).__name__
        finally:
            db.session.remove()

    with patch.object(post_files, "write_new", side_effect=slow_for_the_first):
        first = threading.Thread(
            target=edit, args=(_png("red"),), name="first"
        )
        first.start()
        assert first_writing.wait(10)
        second = threading.Thread(
            target=edit, args=(_png("blue"),), name="second"
        )
        second.start()
        second.join(1)
        go_on.set()
        first.join(10)
        second.join(10)

    stored = posts.get_post_by_id(post_id)
    content = files.get(posts.get_post_content_path(stored))
    assert util.get_sha1(content) == stored.checksum
    assert outcomes["first"] == "committed"
    assert outcomes["second"] != "committed"
    assert _unnamed(data_dir) == []


def test_a_failed_write_leaves_the_old_files_and_no_new_one(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    checksum = post.checksum
    before = _stored(data_dir)
    real = post_files.write_new
    written = []

    def second_fails(path, content):
        written.append(path)
        if len(written) == 2:
            raise OSError("disk full")
        real(path, content)

    posts.update_post_content(post, _png("red"))
    posts.update_post_thumbnail(post, read_asset("gif.gif"))
    with patch.object(post_files, "write_new", side_effect=second_fails):
        with pytest.raises(OSError):
            db.session.flush()
    db.session.rollback()

    assert len(written) == 2
    assert _stored(data_dir) == before
    assert posts.get_post_by_id(post.post_id).checksum == checksum


def test_an_old_file_that_cannot_be_deleted_is_logged(
    data_dir, post_factory, read_asset, caplog
):
    post = _post_with_files(post_factory, read_asset)
    posts.update_post_content(post, _png("red"))
    with patch(
        "szurubooru.func.files.delete", side_effect=OSError("read-only")
    ), caplog.at_level(logging.WARNING, logger="szurubooru.func.post_files"):
        db.session.commit()

    assert "read-only" in caplog.text
    # The committed row names the new files, which are in place.
    assert files.get(posts.get_post_content_path(post)) == _png("red")


def test_a_new_post_has_its_files_once_flushed(
    data_dir, post_factory, read_asset
):
    post = post_factory()
    db.session.add(post)
    posts.update_post_content(post, read_asset("png.png"))
    db.session.flush()

    assert post.file_token is None
    assert files.get(posts.get_post_content_path(post)) == read_asset(
        "png.png"
    )
    assert files.has(posts.get_post_thumbnail_path(post))


def test_a_new_version_never_writes_over_a_file(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset)
    posts.update_post_content(post, _png("red"))
    # As if a file had the new version's name already.
    files.save(posts.get_post_content_path(post), b"already there")
    with pytest.raises(FileExistsError):
        db.session.flush()
    db.session.rollback()

    assert b"already there" in _stored(data_dir).values()
