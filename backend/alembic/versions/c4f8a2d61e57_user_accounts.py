"""user accounts

Profile fields, an active flag and a session version on users; who uploaded each photo and
video; which user made each site status change.

Revision ID: c4f8a2d61e57
Revises: b7d2e4f1a903
Create Date: 2026-11-28
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4f8a2d61e57"
down_revision: str | Sequence[str] | None = "b7d2e4f1a903"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("full_name", sa.String(length=100), nullable=False, server_default=""))
        batch.add_column(sa.Column("designation", sa.String(length=100), nullable=True))
        batch.add_column(sa.Column("division", sa.String(length=100), nullable=True))
        batch.add_column(sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table("media") as batch:
        batch.add_column(sa.Column("uploaded_by", sa.String(), nullable=True))
        batch.create_index("ix_media_uploaded_by", ["uploaded_by"])
    with op.batch_alter_table("videos") as batch:
        batch.add_column(sa.Column("uploaded_by", sa.String(), nullable=True))
        batch.create_index("ix_videos_uploaded_by", ["uploaded_by"])
    with op.batch_alter_table("site_history") as batch:
        batch.add_column(sa.Column("actor_id", sa.String(), nullable=True))
        batch.create_index("ix_site_history_actor_id", ["actor_id"])


def downgrade() -> None:
    with op.batch_alter_table("site_history") as batch:
        batch.drop_index("ix_site_history_actor_id")
        batch.drop_column("actor_id")
    with op.batch_alter_table("videos") as batch:
        batch.drop_index("ix_videos_uploaded_by")
        batch.drop_column("uploaded_by")
    with op.batch_alter_table("media") as batch:
        batch.drop_index("ix_media_uploaded_by")
        batch.drop_column("uploaded_by")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("last_login_at")
        batch.drop_column("token_version")
        batch.drop_column("is_active")
        batch.drop_column("division")
        batch.drop_column("designation")
        batch.drop_column("full_name")
