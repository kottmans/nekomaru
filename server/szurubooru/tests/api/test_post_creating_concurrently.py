"""Two uploads of one file at the same moment (T-010).

Each upload runs in its own thread with its own database connection, as
requests do in the server, and commits for real. They use a schema of their
own, because every test's transaction holds uncommitted tables in the public
schema. A barrier holds both uploads until each has passed the duplicate
check, so the race happens on every run.
"""

import random
import string
import threading
from unittest.mock import patch

import pytest
import sqlalchemy as sa
import sqlalchemy.orm as sa_orm

from szurubooru import api, db, model, rest
from szurubooru.func import posts

TIMEOUT = 60


@pytest.fixture
def separate_schema_sessions(_pg_server):
    schema = "concurrent_" + "".join(
        random.choice(string.ascii_lowercase) for _ in range(8)
    )
    admin = sa.create_engine(_pg_server.url())
    with admin.begin() as conn:
        conn.execute(sa.text('CREATE SCHEMA "%s"' % schema))
    engine = sa.create_engine(
        _pg_server.url(),
        connect_args={"options": "-csearch_path=%s" % schema},
    )
    model.Base.metadata.create_all(engine)
    # As in the server: one session per thread, without autoflush.
    sessions = sa_orm.scoped_session(
        sa_orm.sessionmaker(engine, autoflush=False)
    )
    # Every upload looks up the default tag category.
    category = model.TagCategory("default")
    category.color = "default"
    category.default = True
    sessions().add(category)
    sessions().commit()
    sessions.remove()
    try:
        yield sessions
    finally:
        sessions.remove()
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(sa.text('DROP SCHEMA "%s" CASCADE' % schema))
        admin.dispose()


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
