"""admin-assisted password recovery

Revision ID: d6e8f0a2b4c6
Revises: c5d7e9f1a2b3
Create Date: 2026-08-04
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d6e8f0a2b4c6"
down_revision: Union[str, Sequence[str], None] = "c5d7e9f1a2b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {
        column["name"] for column in inspector.get_columns("v2_users")
    }
    with op.batch_alter_table("v2_users") as batch:
        if "must_change_password" not in columns:
            batch.add_column(
                sa.Column(
                    "must_change_password",
                    sa.Boolean(),
                    nullable=False,
                    server_default=sa.false(),
                )
            )
        if "password_reset_requested_at" not in columns:
            batch.add_column(
                sa.Column(
                    "password_reset_requested_at",
                    sa.DateTime(timezone=True),
                    nullable=True,
                )
            )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {
        column["name"] for column in inspector.get_columns("v2_users")
    }
    with op.batch_alter_table("v2_users") as batch:
        if "password_reset_requested_at" in columns:
            batch.drop_column("password_reset_requested_at")
        if "must_change_password" in columns:
            batch.drop_column("must_change_password")
