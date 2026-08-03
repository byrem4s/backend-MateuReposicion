"""operational workflows, preferences and password recovery

Revision ID: c5d7e9f1a2b3
Revises: b4f6c8d9e0a1
Create Date: 2026-08-02
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c5d7e9f1a2b3"
down_revision: Union[str, Sequence[str], None] = "b4f6c8d9e0a1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    recommendation_columns = {
        column["name"]
        for column in inspector.get_columns("v2_recommendations")
    }
    if "source_type" not in recommendation_columns:
        with op.batch_alter_table("v2_recommendations") as batch:
            batch.add_column(
                sa.Column(
                    "source_type",
                    sa.String(length=30),
                    nullable=False,
                    server_default="ALGORITHM",
                )
            )

    inspector = sa.inspect(op.get_bind())
    transfer_columns = {
        column["name"]
        for column in inspector.get_columns("v2_transfers")
    }
    with op.batch_alter_table("v2_transfers") as batch:
        if "transfer_type" not in transfer_columns:
            batch.add_column(
                sa.Column(
                    "transfer_type",
                    sa.String(length=40),
                    nullable=False,
                    server_default="F8",
                )
            )
        if "request_note" not in transfer_columns:
            batch.add_column(sa.Column("request_note", sa.Text()))
        if "estimated_delivery_date" not in transfer_columns:
            batch.add_column(sa.Column("estimated_delivery_date", sa.Date()))

    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    if "v2_user_notification_preferences" not in tables:
        op.create_table(
            "v2_user_notification_preferences",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("notification_type", sa.String(length=50), nullable=False),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["v2_users.id"]),
            sa.UniqueConstraint(
                "user_id",
                "notification_type",
                name="uq_v2_user_notification_preference",
            ),
        )
        op.create_index(
            "ix_v2_user_notification_preferences_user_id",
            "v2_user_notification_preferences",
            ["user_id"],
        )
        op.create_index(
            "ix_v2_user_notification_preferences_notification_type",
            "v2_user_notification_preferences",
            ["notification_type"],
        )

    if "v2_password_reset_tokens" not in tables:
        op.create_table(
            "v2_password_reset_tokens",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("token_hash", sa.String(length=64), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True)),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["v2_users.id"]),
            sa.UniqueConstraint("token_hash"),
        )
        op.create_index(
            "ix_v2_password_reset_tokens_user_id",
            "v2_password_reset_tokens",
            ["user_id"],
        )
        op.create_index(
            "ix_v2_password_reset_tokens_token_hash",
            "v2_password_reset_tokens",
            ["token_hash"],
            unique=True,
        )
        op.create_index(
            "ix_v2_password_reset_tokens_expires_at",
            "v2_password_reset_tokens",
            ["expires_at"],
        )


def downgrade() -> None:
    op.drop_table("v2_password_reset_tokens")
    op.drop_table("v2_user_notification_preferences")
    with op.batch_alter_table("v2_transfers") as batch:
        batch.drop_column("estimated_delivery_date")
        batch.drop_column("request_note")
        batch.drop_column("transfer_type")
    with op.batch_alter_table("v2_recommendations") as batch:
        batch.drop_column("source_type")
