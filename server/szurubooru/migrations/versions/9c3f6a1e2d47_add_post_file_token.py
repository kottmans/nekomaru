"""
Add post file tokens

Revision ID: 9c3f6a1e2d47
Created at: 2026-12-11 22:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "9c3f6a1e2d47"
down_revision = "a26be277dcfd"
branch_labels = None
depends_on = None


def upgrade():
    # A post's changed files get names of their own (T-034). Existing posts
    # keep theirs until their files next change.
    op.add_column(
        "post", sa.Column("file_token", sa.Unicode(32), nullable=True)
    )


def downgrade():
    # Files of posts changed since the upgrade carry a token in their names,
    # which the earlier server does not know: going back restores the
    # database and the media taken together before the upgrade.
    op.drop_column("post", "file_token")
