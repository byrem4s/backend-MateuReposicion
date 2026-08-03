"""batch distribution and targeted notifications

Revision ID: b4f6c8d9e0a1
Revises: 9d3e4f5a6b7c
Create Date: 2026-07-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b4f6c8d9e0a1"
down_revision: Union[str, Sequence[str], None] = "9d3e4f5a6b7c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    table_names = set(inspector.get_table_names())

    # SQLite batch migrations can leave this table behind if the process is
    # interrupted. It is an Alembic work table, never application data.
    if "_alembic_tmp_v2_excel_batches" in table_names:
        op.drop_table("_alembic_tmp_v2_excel_batches")

    inspector = sa.inspect(bind)
    batch_columns = {
        column["name"]
        for column in inspector.get_columns("v2_excel_batches")
    }
    batch_foreign_keys = {
        tuple(foreign_key.get("constrained_columns") or ())
        for foreign_key in inspector.get_foreign_keys("v2_excel_batches")
    }
    needs_distributor_fk = (
        "distributed_by_id" in batch_columns
        and ("distributed_by_id",) not in batch_foreign_keys
    )
    missing_batch_columns = {
        "enforce_sales_period",
        "distributed_at",
        "distributed_by_id",
    } - batch_columns

    if missing_batch_columns or needs_distributor_fk:
        with op.batch_alter_table("v2_excel_batches") as batch:
            if "enforce_sales_period" in missing_batch_columns:
                batch.add_column(
                    sa.Column(
                        "enforce_sales_period",
                        sa.Boolean(),
                        nullable=False,
                        server_default=sa.false(),
                    )
                )
            if "distributed_at" in missing_batch_columns:
                batch.add_column(
                    sa.Column("distributed_at", sa.DateTime(timezone=True))
                )
            if "distributed_by_id" in missing_batch_columns:
                batch.add_column(
                    sa.Column("distributed_by_id", sa.Integer())
                )
            if (
                "distributed_by_id" in missing_batch_columns
                or needs_distributor_fk
            ):
                batch.create_foreign_key(
                    "fk_v2_excel_batches_distributed_by",
                    "v2_users",
                    ["distributed_by_id"],
                    ["id"],
                )

    inspector = sa.inspect(bind)
    if "v2_user_notifications" not in inspector.get_table_names():
        op.create_table(
            "v2_user_notifications",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column(
                "notification_type",
                sa.String(length=50),
                nullable=False,
            ),
            sa.Column("title", sa.String(length=180), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column(
                "severity",
                sa.String(length=20),
                nullable=False,
                server_default="INFO",
            ),
            sa.Column("batch_id", sa.Integer()),
            sa.Column("transfer_id", sa.Integer()),
            sa.Column("dedupe_key", sa.String(length=255), unique=True),
            sa.Column(
                "is_read",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
            sa.Column("read_at", sa.DateTime(timezone=True)),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["user_id"], ["v2_users.id"]),
            sa.ForeignKeyConstraint(
                ["batch_id"],
                ["v2_excel_batches.id"],
            ),
            sa.ForeignKeyConstraint(["transfer_id"], ["v2_transfers.id"]),
        )

    inspector = sa.inspect(bind)
    notification_indexes = {
        index["name"]
        for index in inspector.get_indexes("v2_user_notifications")
    }
    required_indexes = (
        (
            "ix_v2_user_notifications_user_id",
            ["user_id"],
            False,
        ),
        (
            "ix_v2_user_notifications_notification_type",
            ["notification_type"],
            False,
        ),
        (
            "ix_v2_user_notifications_batch_id",
            ["batch_id"],
            False,
        ),
        (
            "ix_v2_user_notifications_transfer_id",
            ["transfer_id"],
            False,
        ),
        (
            "ix_v2_user_notifications_dedupe_key",
            ["dedupe_key"],
            True,
        ),
        (
            "ix_v2_user_notifications_is_read",
            ["is_read"],
            False,
        ),
    )
    for index_name, columns, unique in required_indexes:
        if index_name not in notification_indexes:
            op.create_index(
                index_name,
                "v2_user_notifications",
                columns,
                unique=unique,
            )


def downgrade() -> None:
    op.drop_table("v2_user_notifications")
    with op.batch_alter_table("v2_excel_batches") as batch:
        batch.drop_constraint(
            "fk_v2_excel_batches_distributed_by",
            type_="foreignkey",
        )
        batch.drop_column("distributed_by_id")
        batch.drop_column("distributed_at")
        batch.drop_column("enforce_sales_period")
