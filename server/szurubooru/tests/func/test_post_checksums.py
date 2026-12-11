"""One post per file (T-010): lookups, the duplicate check and what the
mapping of the unique index's refusal leaves alone. The mapping itself is
tested on real sessions in tests/api/test_post_creating_concurrently.py,
because it rolls the session back."""

import pytest
import sqlalchemy as sa

from szurubooru import db, model
from szurubooru.func import posts, util


@pytest.fixture(autouse=True)
def inject_config(tmpdir, config_injector):
    config_injector(
        {
            "data_dir": str(tmpdir.mkdir("data")),
            "data_url": "example.com",
            "thumbnails": {"post_width": 300, "post_height": 300},
            "secret": "test",
            "allow_broken_uploads": False,
        }
    )


def _without_unique_index():
    """Duplicates as a database migrated before T-010 can hold them. The test
    transaction is rolled back afterwards, index included."""
    db.session.execute(sa.text("DROP INDEX %s" % posts.CHECKSUM_INDEX))


def test_the_model_declares_the_unique_index():
    indexes = {index.name: index for index in model.Post.__table__.indexes}
    assert indexes[posts.CHECKSUM_INDEX].unique
    assert [c.name for c in indexes[posts.CHECKSUM_INDEX].columns] == [
        "checksum"
    ]


def test_stored_duplicates_resolve_to_the_oldest_post(
    post_factory, read_asset
):
    _without_unique_index()
    content = read_asset("png.png")
    checksum = util.get_sha1(content)
    newer = post_factory(id=20, checksum=checksum)
    older = post_factory(id=10, checksum=checksum)
    db.session.add_all([newer, older])
    db.session.flush()
    assert posts.try_get_post_by_checksum(checksum).post_id == 10
    assert posts.search_by_image_exact(content).post_id == 10
    third = post_factory(id=30)
    db.session.add(third)
    db.session.flush()
    with pytest.raises(posts.PostAlreadyUploadedError) as error:
        posts.update_post_content(third, content)
    assert error.value.extra_fields["otherPostId"] == 10


def test_lookup_without_a_match_returns_none():
    assert posts.try_get_post_by_checksum("absent") is None


def test_the_duplicate_check_leaves_the_post_unchanged(
    post_factory, read_asset
):
    content = read_asset("png.png")
    stored = post_factory()
    other = post_factory(checksum="other-checksum")
    db.session.add_all([stored, other])
    db.session.flush()
    posts.update_post_content(stored, content)
    db.session.flush()
    with pytest.raises(posts.PostAlreadyUploadedError):
        posts.update_post_content(other, content)
    assert other.checksum == "other-checksum"
    db.session.flush()
    assert (
        db.session.query(model.Post.checksum)
        .filter(model.Post.post_id == other.post_id)
        .scalar()
        == "other-checksum"
    )


def test_other_integrity_errors_are_not_reported_as_duplicates(
    post_factory,
):
    post = post_factory()
    db.session.add(post)
    db.session.commit()
    with pytest.raises(sa.exc.IntegrityError):
        with posts.duplicates_stored_concurrently(db.session):
            clash = post_factory(id=post.post_id)
            db.session.add(clash)
            db.session.flush()


def test_errors_other_than_integrity_errors_pass_through():
    with pytest.raises(ValueError):
        with posts.duplicates_stored_concurrently(db.session):
            raise ValueError("unrelated")
