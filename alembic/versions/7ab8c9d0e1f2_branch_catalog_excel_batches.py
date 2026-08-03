"""branch catalog and auditable Excel batches

Revision ID: 7ab8c9d0e1f2
Revises: 20f4db6dee43
Create Date: 2026-07-29
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7ab8c9d0e1f2"
down_revision: Union[str, Sequence[str], None] = "20f4db6dee43"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("v2_branches") as batch:
        batch.add_column(
            sa.Column(
                "is_selling",
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            )
        )
        batch.add_column(
            sa.Column(
                "business_group",
                sa.String(length=40),
                nullable=False,
                server_default="MATEU",
            )
        )
        batch.add_column(
            sa.Column(
                "branch_type",
                sa.String(length=40),
                nullable=False,
                server_default="LINE",
            )
        )
        batch.add_column(
            sa.Column(
                "discipline",
                sa.String(length=40),
                nullable=False,
                server_default="MULTI",
            )
        )
        batch.add_column(
            sa.Column(
                "sales_channel",
                sa.String(length=30),
                nullable=False,
                server_default="STORE",
            )
        )
        batch.add_column(
            sa.Column(
                "is_outlet",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
        batch.add_column(
            sa.Column(
                "accepts_adult",
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            )
        )
        batch.add_column(
            sa.Column(
                "accepts_kids",
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            )
        )
        batch.add_column(
            sa.Column(
                "kids_profile",
                sa.String(length=30),
                nullable=False,
                server_default="LIMITED",
            )
        )
        batch.add_column(
            sa.Column(
                "working_days",
                sa.JSON(),
                nullable=False,
                server_default=sa.text("'[0,1,2,3,4,5]'"),
            )
        )
        batch.add_column(
            sa.Column(
                "demand_weight",
                sa.Float(),
                nullable=False,
                server_default="1.0",
            )
        )
        batch.add_column(
            sa.Column("outlet_priority", sa.Integer(), nullable=True)
        )

    op.create_table(
        "v2_excel_batches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("public_id", sa.String(length=40), nullable=False),
        sa.Column("mode", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("period_from", sa.Date(), nullable=False),
        sa.Column("period_to", sa.Date(), nullable=False),
        sa.Column("expected_branch_codes", sa.JSON(), nullable=False),
        sa.Column("stock_snapshot_at", sa.DateTime(timezone=True)),
        sa.Column(
            "analysis_snapshot",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("run_id", sa.Integer()),
        sa.Column("error_summary", sa.Text()),
        sa.Column("created_by_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["run_id"], ["v2_analysis_runs.id"]),
        sa.ForeignKeyConstraint(["created_by_id"], ["v2_users.id"]),
        sa.UniqueConstraint("public_id"),
    )
    op.create_index(
        "ix_v2_excel_batches_public_id",
        "v2_excel_batches",
        ["public_id"],
        unique=True,
    )
    op.create_index(
        "ix_v2_excel_batches_mode",
        "v2_excel_batches",
        ["mode"],
    )
    op.create_index(
        "ix_v2_excel_batches_status",
        "v2_excel_batches",
        ["status"],
    )
    op.create_index(
        "ix_v2_excel_batches_run_id",
        "v2_excel_batches",
        ["run_id"],
    )

    op.create_table(
        "v2_excel_uploads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("batch_id", sa.Integer(), nullable=False),
        sa.Column("file_type", sa.String(length=20), nullable=False),
        sa.Column("scope_key", sa.String(length=120), nullable=False),
        sa.Column("branch_id", sa.Integer()),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("errors", sa.JSON(), nullable=False),
        sa.Column("uploaded_by_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["batch_id"], ["v2_excel_batches.id"]),
        sa.ForeignKeyConstraint(["branch_id"], ["v2_branches.id"]),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["v2_users.id"]),
        sa.UniqueConstraint(
            "batch_id",
            "scope_key",
            name="uq_v2_excel_upload_batch_scope",
        ),
    )
    op.create_index(
        "ix_v2_excel_uploads_batch_id",
        "v2_excel_uploads",
        ["batch_id"],
    )
    op.create_index(
        "ix_v2_excel_uploads_branch_id",
        "v2_excel_uploads",
        ["branch_id"],
    )

    _create_row_table("v2_excel_sale_rows", sales=True)
    _create_row_table("v2_excel_stock_rows", sales=False)


def _create_row_table(name: str, *, sales: bool) -> None:
    columns = [
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("batch_id", sa.Integer(), nullable=False),
        sa.Column("upload_id", sa.Integer(), nullable=False),
        sa.Column("branch_id", sa.Integer(), nullable=False),
        sa.Column("sku", sa.String(length=120), nullable=False),
        sa.Column("size", sa.String(length=60), nullable=False),
    ]
    if sales:
        columns.extend(
            [
                sa.Column("units_sold", sa.Integer(), nullable=False),
                sa.Column("days_with_stock", sa.Integer()),
            ]
        )
    else:
        columns.extend(
            [
                sa.Column("physical_stock", sa.Integer(), nullable=False),
                sa.Column("reserved_stock", sa.Integer(), nullable=False),
                sa.Column("inbound_stock", sa.Integer(), nullable=False),
                sa.Column("outbound_stock", sa.Integer(), nullable=False),
            ]
        )
    columns.extend(
        [
            sa.Column("brand", sa.String(length=120)),
            sa.Column("category", sa.String(length=120)),
            sa.Column("discipline", sa.String(length=120)),
            sa.Column("gender", sa.String(length=80)),
            sa.Column("group_1", sa.String(length=120)),
            sa.Column("group_2", sa.String(length=120)),
            sa.Column("description", sa.Text()),
            sa.Column("source_row", sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint(
                ["batch_id"],
                ["v2_excel_batches.id"],
            ),
            sa.ForeignKeyConstraint(
                ["upload_id"],
                ["v2_excel_uploads.id"],
            ),
            sa.ForeignKeyConstraint(
                ["branch_id"],
                ["v2_branches.id"],
            ),
            sa.UniqueConstraint(
                "batch_id",
                "branch_id",
                "sku",
                "size",
                name=(
                    "uq_v2_excel_sale_batch_branch_variant"
                    if sales
                    else "uq_v2_excel_stock_batch_branch_variant"
                ),
            ),
        ]
    )
    op.create_table(name, *columns)
    for column in ("batch_id", "upload_id", "branch_id", "sku", "size"):
        op.create_index(f"ix_{name}_{column}", name, [column])


def downgrade() -> None:
    for table in ("v2_excel_stock_rows", "v2_excel_sale_rows"):
        for column in ("size", "sku", "branch_id", "upload_id", "batch_id"):
            op.drop_index(f"ix_{table}_{column}", table_name=table)
        op.drop_table(table)
    op.drop_index(
        "ix_v2_excel_uploads_branch_id",
        table_name="v2_excel_uploads",
    )
    op.drop_index(
        "ix_v2_excel_uploads_batch_id",
        table_name="v2_excel_uploads",
    )
    op.drop_table("v2_excel_uploads")
    for index in (
        "ix_v2_excel_batches_run_id",
        "ix_v2_excel_batches_status",
        "ix_v2_excel_batches_mode",
        "ix_v2_excel_batches_public_id",
    ):
        op.drop_index(index, table_name="v2_excel_batches")
    op.drop_table("v2_excel_batches")

    with op.batch_alter_table("v2_branches") as batch:
        for column in (
            "outlet_priority",
            "demand_weight",
            "working_days",
            "kids_profile",
            "accepts_kids",
            "accepts_adult",
            "is_outlet",
            "sales_channel",
            "discipline",
            "branch_type",
            "business_group",
            "is_selling",
        ):
            batch.drop_column(column)
