"""
Make post checksums unique

Revision ID: a26be277dcfd
Created at: 2026-12-10 23:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "a26be277dcfd"
down_revision = "5b5c940b4e78"
branch_labels = None
depends_on = None

# How many groups of duplicates the refusal lists.
SHOWN = 10


def upgrade():
    # Two uploads of one file at the same moment could both pass the server's
    # duplicate check (T-010). The index makes the database refuse the second.
    # It cannot be built while duplicates exist, so they are reported first
    # and the migration stops, which keeps the server from starting.
    groups = (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT array_agg(id ORDER BY id) FROM post "
                "GROUP BY checksum HAVING count(*) > 1 ORDER BY min(id)"
            )
        )
        .fetchall()
    )
    if groups:
        listed = "; ".join(
            ", ".join("#%d" % post_id for post_id in row[0])
            for row in groups[:SHOWN]
        )
        if len(groups) > SHOWN:
            listed += "; and %d more groups" % (len(groups) - SHOWN)
        raise RuntimeError(
            "Cannot make post checksums unique: %d %s stored in more than "
            "one post (%s). Merge or delete the extra posts, then start the "
            "server again."
            % (
                len(groups),
                "file is" if len(groups) == 1 else "files are",
                listed,
            )
        )
    op.create_index(
        op.f("ix_post_checksum"), "post", ["checksum"], unique=True
    )


def downgrade():
    op.drop_index(op.f("ix_post_checksum"), table_name="post")
