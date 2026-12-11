"""Two uploads of one file at the same moment (T-010).

Each upload runs in its own thread with its own database connection, as
requests do in the server, and commits for real. They use a schema of their
own, because every test's transaction holds uncommitted tables in the public
schema. A barrier holds both uploads until each has passed the duplicate
check, so the race happens on every run.
"""

import re
import threading
from unittest.mock import patch

import pytest
import sqlalchemy as sa

from szurubooru import api, db, errors, model, rest
from szurubooru.func import posts

TIMEOUT = 60


def test_a_refusal_by_the_index_reports_the_stored_post(
    tmpdir, config_injector, separate_schema_sessions, post_factory
):
    # The error names the stored post's content URL.
    config_injector(
        {
            "data_dir": str(tmpdir.mkdir("data")),
            "data_url": "example.com",
            "thumbnails": {"post_width": 300, "post_height": 300},
            "secret": "test",
        }
    )
    with patch("szurubooru.db.session", separate_schema_sessions):
        session = separate_schema_sessions()
        stored = post_factory(checksum="same-file")
        session.add(stored)
        session.commit()
        stored_id = stored.post_id
        with pytest.raises(posts.PostAlreadyUploadedError) as error:
            with posts.duplicates_stored_concurrently(session):
                # As if another request had stored the file after this one's
                # duplicate check: the insert reaches the unique index.
                session.add(post_factory(checksum="same-file"))
                session.flush()
        assert error.value.extra_fields["otherPostId"] == stored_id
        assert session.query(model.Post).count() == 1
        separate_schema_sessions.remove()


@pytest.fixture
def refusals(tmpdir, config_injector, separate_schema_sessions):
    """A session whose statements reach the unique index directly, as if
    another request had stored the file after this one's duplicate check."""
    config_injector(
        {
            "data_dir": str(tmpdir.mkdir("data")),
            "data_url": "example.com",
            "thumbnails": {"post_width": 300, "post_height": 300},
            "secret": "test",
            "delete_source_files": False,
        }
    )
    with patch("szurubooru.db.session", separate_schema_sessions):
        yield separate_schema_sessions
        separate_schema_sessions.remove()


def _store(post_factory, checksum):
    post = post_factory(checksum=checksum)
    db.session.add(post)
    db.session.commit()
    return post.post_id


def test_a_refused_update_reports_the_stored_post(refusals, post_factory):
    stored_id = _store(post_factory, "same-file")
    other_id = _store(post_factory, "other-file")
    other = posts.get_post_by_id(other_id)
    with pytest.raises(posts.PostAlreadyUploadedError) as error:
        with posts.duplicates_stored_concurrently(db.session):
            other.checksum = "same-file"
            db.session.flush()
    assert error.value.extra_fields["otherPostId"] == stored_id
    assert posts.get_post_by_id(other_id).checksum == "other-file"


def test_a_refused_row_of_a_multi_row_insert_reports_the_stored_post(
    refusals, post_factory
):
    # Such as an animated GIF stored with its MP4 and WebM copies.
    stored_id = _store(post_factory, "same-file")
    with pytest.raises(posts.PostAlreadyUploadedError) as error:
        with posts.duplicates_stored_concurrently(db.session):
            db.session.add_all(
                [
                    post_factory(checksum="new-1"),
                    post_factory(checksum="same-file"),
                    post_factory(checksum="new-2"),
                ]
            )
            db.session.flush()
    assert error.value.extra_fields["otherPostId"] == stored_id
    assert db.session.query(model.Post).count() == 1


def test_the_refusal_is_read_without_the_server_message(
    refusals, post_factory
):
    # The detail PostgreSQL gives is in the server's language; the refused
    # statement's own parameters are enough.
    stored_id = _store(post_factory, "same-file")
    with patch(
        "szurubooru.func.posts._CHECKSUM_DETAIL", re.compile("(?!)")
    ), pytest.raises(posts.PostAlreadyUploadedError) as error:
        with posts.duplicates_stored_concurrently(db.session):
            db.session.add(post_factory(checksum="same-file"))
            db.session.flush()
    assert error.value.extra_fields["otherPostId"] == stored_id


def test_a_stored_post_deleted_before_the_lookup_asks_to_try_again(
    refusals, post_factory
):
    stored_id = _store(post_factory, "same-file")
    original_lookup = posts.try_get_post_by_checksum

    def lookup_after_the_stored_post_is_deleted(checksum):
        other = refusals.session_factory()
        try:
            other.execute(
                sa.text("DELETE FROM post WHERE id = :id"), {"id": stored_id}
            )
            other.commit()
        finally:
            other.close()
        return original_lookup(checksum)

    with patch(
        "szurubooru.func.posts.try_get_post_by_checksum",
        lookup_after_the_stored_post_is_deleted,
    ), pytest.raises(posts.PostUploadedConcurrentlyError) as error:
        with posts.duplicates_stored_concurrently(db.session):
            db.session.add(post_factory(checksum="same-file"))
            db.session.flush()
    # An integrity error: the API answers 409 Conflict, not a server error.
    assert isinstance(error.value, errors.IntegrityError)
    assert "try again" in str(error.value)
    assert db.session.query(model.Post).count() == 0


def test_two_uploads_of_one_file_create_one_post(
    tmpdir, config_injector, read_asset, separate_schema_sessions
):
    config_injector(
        {
            "data_dir": str(tmpdir.mkdir("data")),
            "data_url": "example.com",
            "thumbnails": {"post_width": 300, "post_height": 300},
            "privileges": {
                "posts:create:anonymous": model.User.RANK_ANONYMOUS,
                "uploads:use_downloader": model.User.RANK_POWER,
            },
            "secret": "test",
            "allow_broken_uploads": False,
        }
    )
    content = read_asset("png.png")
    barrier = threading.Barrier(2, timeout=TIMEOUT)
    original_update_post_safety = posts.update_post_safety

    def update_post_safety_after_both_checked(post, safety):
        # create_post has run update_post_content's duplicate check by now.
        barrier.wait()
        original_update_post_safety(post, safety)

    outcomes = []

    def upload():
        ctx = rest.Context(
            env={"HTTP_ORIGIN": "http://example.com"},
            method=None,
            url=None,
            headers={},
            params={"anonymous": True, "safety": "safe", "tags": []},
            files={"content": content},
        )
        ctx.session = separate_schema_sessions()
        user = model.User()
        user.rank = model.User.RANK_ANONYMOUS
        ctx.user = user
        try:
            outcomes.append(("created", api.post_api.create_post(ctx)))
        except posts.PostAlreadyUploadedError as ex:
            outcomes.append(("duplicate", ex.extra_fields["otherPostId"]))
        except Exception as ex:  # reported by the assertion below
            outcomes.append(("error", repr(ex)))
        finally:
            separate_schema_sessions.remove()

    with patch("szurubooru.db.session", separate_schema_sessions), patch(
        "szurubooru.func.posts.update_post_safety",
        update_post_safety_after_both_checked,
    ), patch("szurubooru.func.posts.serialize_post") as serialize, patch(
        "szurubooru.func.snapshots._post_to_webhooks"
    ):
        serialize.side_effect = lambda post, *_, **__: post.post_id
        threads = [threading.Thread(target=upload) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(TIMEOUT)
        assert not any(thread.is_alive() for thread in threads)

        assert sorted(kind for kind, _ in outcomes) == [
            "created",
            "duplicate",
        ], outcomes
        created_id = next(
            value for kind, value in outcomes if kind == "created"
        )
        duplicate_of = next(
            value for kind, value in outcomes if kind == "duplicate"
        )
        assert duplicate_of == created_id
        session = separate_schema_sessions()
        assert session.query(model.Post).count() == 1
        separate_schema_sessions.remove()
