"""A post's replaced files are written only once the edit commits (T-034).

An edit's new content, custom thumbnail and generated thumbnail used to be
written when the change was flushed. A later step that rejected the edit
rolled the database back to the old checksum while the new bytes stayed at
the post's paths. These tests commit for real, in a schema of their own.
"""

import io
import json
import logging
import os
import threading
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

from szurubooru import api, db, model
from szurubooru.func import file_uploads, files, post_files, posts, util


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


def _staged(data_dir):
    """Staged files, backups and journals: none is left once an edit ends."""
    return [
        path
        for path in _stored(data_dir)
        if path.startswith(post_files.DIRECTORY + "/")
    ]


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
    posts.update_post_content(post, read_asset("bmp.bmp"))
    posts.update_post_thumbnail(post, read_asset("gif.gif"))
    db.session.flush()
    # Flushed, not committed: nothing is replaced yet.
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
        files={"content": read_asset("bmp.bmp")},
        user=user,
    )
    ctx.session = db.session

    # The tags step flushes the new content; the safety step then fails.
    with pytest.raises(posts.InvalidPostSafetyError):
        api.post_api.update_post(ctx, {"post_id": post.post_id})
    db.session.rollback()

    assert _stored(data_dir) == before
    assert posts.get_post_by_id(post.post_id).checksum == checksum


def test_a_committed_edit_replaces_the_files(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset)
    content_path = posts.get_post_content_path(post)
    thumbnail_path = posts.get_post_thumbnail_path(post)
    old_thumbnail = files.get(thumbnail_path)
    posts.update_post_content(post, read_asset("jpeg.jpg"))
    db.session.flush()
    assert posts.get_post_content_path(post) != content_path

    db.session.commit()

    assert files.get(posts.get_post_content_path(post)) == read_asset(
        "jpeg.jpg"
    )
    assert files.get(thumbnail_path) == posts._thumbnail_of(
        read_asset("jpeg.jpg")
    )
    assert files.get(thumbnail_path) != old_thumbnail
    assert _staged(data_dir) == []


def test_a_committed_edit_of_the_same_type_replaces_the_file_in_place(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset)
    path = posts.get_post_content_path(post)
    # The same image with bytes after its end: another file of the same type.
    other_png = read_asset("png.png") + b"tail"
    posts.update_post_content(post, other_png)
    db.session.flush()
    assert files.get(path) == read_asset("png.png")

    db.session.commit()

    assert posts.get_post_content_path(post) == path
    assert files.get(path) == other_png


def test_an_edit_in_a_savepoint_closed_or_rolled_back_keeps_the_files(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    before = _stored(data_dir)
    for end in ("close", "rollback"):
        savepoint = db.session.begin_nested()
        posts.update_post_content(post, read_asset("bmp.bmp"))
        posts.update_post_thumbnail(post, None)
        db.session.flush()
        getattr(savepoint, end)()
        db.session.commit()
        assert _stored(data_dir) == before, end


def test_an_edit_in_a_released_savepoint_waits_for_the_outer_commit(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset)
    with db.session.begin_nested():
        posts.update_post_content(post, read_asset("bmp.bmp"))
    assert files.get(posts.get_post_content_path(post)) is None

    db.session.commit()

    assert files.get(posts.get_post_content_path(post)) == read_asset(
        "bmp.bmp"
    )
    assert _staged(data_dir) == []


def test_the_thumbnail_follows_content_replaced_in_an_earlier_flush(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    posts.update_post_content(post, read_asset("bmp.bmp"))
    db.session.flush()
    # A later flush of the same transaction removes the custom thumbnail:
    # the generated one comes from the new content, not yet in place. As in
    # the edit handler, the edit time changes with it.
    posts.update_post_thumbnail(post, None)
    post.last_edit_time = datetime(2001, 1, 1)
    db.session.flush()

    db.session.commit()

    assert files.get(posts.get_post_thumbnail_path(post)) == (
        posts._thumbnail_of(read_asset("bmp.bmp"))
    )
    assert not files.has(posts.get_post_thumbnail_backup_path(post))


def test_removing_a_custom_thumbnail_is_undone_by_a_rollback(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    before = _stored(data_dir)
    posts.update_post_thumbnail(post, None)
    post.last_edit_time = datetime(2001, 1, 1)
    db.session.flush()
    assert files.has(posts.get_post_thumbnail_backup_path(post))

    db.session.rollback()

    assert _stored(data_dir) == before
    assert files.get(posts.get_post_thumbnail_backup_path(post)) == (
        read_asset("jpeg.jpg")
    )


def test_a_new_post_has_its_files_once_flushed(
    data_dir, post_factory, read_asset
):
    post = post_factory()
    db.session.add(post)
    posts.update_post_content(post, read_asset("png.png"))
    db.session.flush()

    assert files.get(posts.get_post_content_path(post)) == read_asset(
        "png.png"
    )
    assert files.has(posts.get_post_thumbnail_path(post))
    assert _staged(data_dir) == []


def _png(color):
    """A PNG of its own colour: another file of the same type."""
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (32, 32), color).save(buffer, "PNG")
    return buffer.getvalue()


def test_a_failed_move_stops_the_commit_and_restores_the_files(
    data_dir, post_factory, read_asset
):
    # T-034-F002: the files are moved before the database commits; a move
    # that fails stops the commit, and the moves before it are undone.
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    post_id, checksum = post.post_id, post.checksum
    before = _stored(data_dir)
    posts.update_post_content(post, _png("red"))
    posts.update_post_thumbnail(post, None)
    post.last_edit_time = datetime(2001, 1, 1)
    db.session.flush()
    real = files.replace
    moved = []

    def second_fails(source, target):
        moved.append(target)
        if len(moved) == 2:
            raise OSError("disk full")
        real(source, target)

    with patch("szurubooru.func.files.replace", side_effect=second_fails):
        with pytest.raises(OSError):
            db.session.commit()
    db.session.rollback()

    assert len(moved) == 2
    assert _stored(data_dir) == before
    assert posts.get_post_by_id(post_id).checksum == checksum


def test_an_edit_waits_for_the_files_of_an_edit_before_it(
    data_dir, post_factory, read_asset
):
    # T-034-F001: the first edit's files move while it still holds its row,
    # so a second edit of the same post cannot commit and publish between.
    post = _post_with_files(post_factory, read_asset)
    post_id = post.post_id
    db.session.remove()
    first_moving, go_on = threading.Event(), threading.Event()
    real = files.replace
    outcomes = {}

    def slow_for_the_first(source, target):
        if threading.current_thread().name == "first":
            first_moving.set()
            go_on.wait(10)
        real(source, target)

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

    with patch(
        "szurubooru.func.files.replace", side_effect=slow_for_the_first
    ):
        first = threading.Thread(
            target=edit, args=(_png("red"),), name="first"
        )
        first.start()
        assert first_moving.wait(10)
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
    # Whatever the order, the file on disk is the one the row names.
    assert util.get_sha1(content) == stored.checksum
    # The second read the post before the first committed, and is refused
    # once it gets the row (a stale version, or the first's new signature).
    assert outcomes["first"] == "committed"
    assert outcomes["second"] != "committed"
    assert _staged(data_dir) == []


def test_an_abandoned_savepoint_gives_no_bytes_to_a_later_thumbnail(
    data_dir, post_factory, read_asset
):
    # T-034-F003: closing a savepoint while one begun inside it is active
    # leaves the inner one without an end of its own.
    post = _post_with_files(post_factory, read_asset, thumbnail="jpeg.jpg")
    original = files.get(posts.get_post_content_path(post))
    outer = db.session.begin_nested()
    db.session.begin_nested()
    posts.update_post_content(post, _png("red"))
    db.session.flush()
    outer.close()
    db.session.expire(post)
    posts.update_post_thumbnail(post, None)
    post.last_edit_time = datetime(2001, 1, 1)

    db.session.commit()

    assert files.get(posts.get_post_content_path(post)) == original
    assert files.get(posts.get_post_thumbnail_path(post)) == (
        posts._thumbnail_of(original)
    )
    assert _staged(data_dir) == []


def _interrupted(post, content, commit):
    """An edit whose files were published, and whose transaction then ended
    without the server settling them, as when it stops at that moment."""
    posts.update_post_content(post, content)
    db.session.flush()
    session = db.session()
    root = session.get_transaction()
    changes = session.info.pop(post_files._CHANGES)[root]
    txid = session.info.pop(post_files._TXIDS)[root]
    post_files._publish(changes, txid)
    if commit:
        db.session.commit()
    else:
        db.session.rollback()
    return txid


def test_recovery_undoes_the_files_of_an_edit_that_did_not_commit(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset)
    before = _stored(data_dir)
    _interrupted(post, _png("red"), commit=False)
    assert _stored(data_dir) != before

    post_files.recover()

    assert _stored(data_dir) == before


def test_recovery_keeps_the_files_of_an_edit_that_committed(
    data_dir, post_factory, read_asset
):
    post = _post_with_files(post_factory, read_asset)
    post_id = post.post_id
    _interrupted(post, _png("red"), commit=True)
    assert _staged(data_dir) != []

    post_files.recover()

    stored = posts.get_post_by_id(post_id)
    content = files.get(posts.get_post_content_path(stored))
    assert content == _png("red")
    assert util.get_sha1(content) == stored.checksum
    assert _staged(data_dir) == []


def test_recovery_finishes_a_committed_step_left_undone(
    data_dir, post_factory, read_asset
):
    # As when the server stopped before its moves reached the disk.
    post = _post_with_files(post_factory, read_asset)
    post_id = post.post_id
    posts.update_post_content(post, _png("red"))
    db.session.flush()
    session = db.session()
    root = session.get_transaction()
    changes = session.info.pop(post_files._CHANGES)[root]
    txid = session.info.pop(post_files._TXIDS)[root]
    steps = [
        {"op": "replace", "staged": c[1], "target": c[2], "backup": "x/y"}
        for c in changes
    ]
    files.save(
        post_files.DIRECTORY + "/journal-test.json",
        json.dumps({"txid": txid, "steps": steps}).encode(),
    )
    db.session.commit()

    post_files.recover()

    stored = posts.get_post_by_id(post_id)
    assert files.get(posts.get_post_content_path(stored)) == _png("red")
    assert _staged(data_dir) == []


def test_recovery_leaves_what_it_cannot_settle_and_removes_strays(
    data_dir, caplog
):
    files.save(post_files.DIRECTORY + "/staged-kept", b"kept")
    files.save(
        post_files.DIRECTORY + "/journal-unknown.json",
        json.dumps(
            {
                "txid": None,
                "steps": [
                    {
                        "op": "replace",
                        "staged": post_files.DIRECTORY + "/staged-kept",
                        "target": "posts/1_x.png",
                        "backup": post_files.DIRECTORY + "/backup-kept",
                    }
                ],
            }
        ).encode(),
    )
    files.save(post_files.DIRECTORY + "/staged-stray", b"stray")

    with caplog.at_level(logging.ERROR, logger="szurubooru.func.post_files"):
        post_files.recover()

    assert sorted(_staged(data_dir)) == [
        post_files.DIRECTORY + "/journal-unknown.json",
        post_files.DIRECTORY + "/staged-kept",
    ]
    assert "left as they are" in caplog.text


def test_old_uploads_are_purged_without_touching_post_changes(data_dir):
    # T-034-F002: a replacement waiting for its commit is not an upload.
    files.save(post_files.DIRECTORY + "/staged-waiting", b"waiting")
    files.save("temporary-uploads/old.dat", b"old")

    class Later(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.now(tz) + timedelta(days=2)

    with patch("szurubooru.func.file_uploads.datetime", Later):
        file_uploads.purge_old_uploads()

    assert files.has(post_files.DIRECTORY + "/staged-waiting")
    assert not files.has("temporary-uploads/old.dat")
