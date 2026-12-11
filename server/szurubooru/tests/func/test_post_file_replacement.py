"""A post's replaced files are written only once the edit commits (T-034).

An edit's new content, custom thumbnail and generated thumbnail used to be
written when the change was flushed. A later step that rejected the edit
rolled the database back to the old checksum while the new bytes stayed at
the post's paths. These tests commit for real, in a schema of their own.
"""

import logging
import os
from datetime import datetime
from unittest.mock import patch

import pytest

from szurubooru import api, db, model
from szurubooru.func import files, posts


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
    return [
        path
        for path in _stored(data_dir)
        if path.startswith("temporary-uploads/replace-")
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


def test_a_file_that_cannot_be_moved_after_the_commit_is_logged(
    data_dir, post_factory, read_asset, caplog
):
    post = _post_with_files(post_factory, read_asset)
    posts.update_post_content(post, read_asset("bmp.bmp"))
    db.session.flush()
    with patch(
        "szurubooru.func.files.replace", side_effect=OSError("disk full")
    ), caplog.at_level(logging.WARNING, logger="szurubooru.func.posts"):
        db.session.commit()

    assert "disk full" in caplog.text
    assert posts.get_post_by_id(post.post_id).mime_type == "image/bmp"
