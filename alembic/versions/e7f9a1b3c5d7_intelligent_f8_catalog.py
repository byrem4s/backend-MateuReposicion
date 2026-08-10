"""intelligent F8 acceptance and TS product catalog

Revision ID: e7f9a1b3c5d7
Revises: d6e8f0a2b4c6
Create Date: 2026-08-10
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e7f9a1b3c5d7"
down_revision: Union[str, Sequence[str], None] = "d6e8f0a2b4c6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(table: str) -> set[str]:
    return {item["name"] for item in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    batch_columns = _columns("v2_excel_batches")
    with op.batch_alter_table("v2_excel_batches") as batch:
        if "catalog_snapshot_at" not in batch_columns:
            batch.add_column(sa.Column("catalog_snapshot_at", sa.DateTime(timezone=True)))
        if "f8_revision" not in batch_columns:
            batch.add_column(sa.Column("f8_revision", sa.Integer(), nullable=False, server_default="0"))
        if "accepted_revision" not in batch_columns:
            batch.add_column(sa.Column("accepted_revision", sa.Integer()))
        if "accepted_at" not in batch_columns:
            batch.add_column(sa.Column("accepted_at", sa.DateTime(timezone=True)))
        if "accepted_by_id" not in batch_columns:
            batch.add_column(sa.Column("accepted_by_id", sa.Integer()))
            batch.create_foreign_key(
                "fk_v2_excel_batches_accepted_by_id_users",
                "v2_users",
                ["accepted_by_id"],
                ["id"],
            )

    sale_columns = _columns("v2_excel_sale_rows")
    with op.batch_alter_table("v2_excel_sale_rows") as batch:
        additions = {
            "source_item_id": sa.Column("source_item_id", sa.String(length=80)),
            "gross_units_sold": sa.Column("gross_units_sold", sa.Integer(), nullable=False, server_default="0"),
            "returned_units": sa.Column("returned_units", sa.Integer(), nullable=False, server_default="0"),
            "net_sales_amount": sa.Column("net_sales_amount", sa.Float()),
            "group_3": sa.Column("group_3", sa.String(length=160)),
            "price_list": sa.Column("price_list", sa.String(length=120)),
            "retail_price": sa.Column("retail_price", sa.Float()),
            "days_since_last_sale": sa.Column("days_since_last_sale", sa.Integer()),
        }
        for name, column in additions.items():
            if name not in sale_columns:
                batch.add_column(column)
        if "source_item_id" not in sale_columns:
            batch.create_index("ix_v2_excel_sale_rows_source_item_id", ["source_item_id"])

    stock_columns = _columns("v2_excel_stock_rows")
    with op.batch_alter_table("v2_excel_stock_rows") as batch:
        additions = {
            "source_item_id": sa.Column("source_item_id", sa.String(length=80)),
            "group_3": sa.Column("group_3", sa.String(length=160)),
            "price_list": sa.Column("price_list", sa.String(length=120)),
            "retail_price": sa.Column("retail_price", sa.Float()),
            "days_since_last_sale": sa.Column("days_since_last_sale", sa.Integer()),
        }
        for name, column in additions.items():
            if name not in stock_columns:
                batch.add_column(column)
        if "source_item_id" not in stock_columns:
            batch.create_index("ix_v2_excel_stock_rows_source_item_id", ["source_item_id"])

    if "v2_excel_catalog_rows" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            "v2_excel_catalog_rows",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("batch_id", sa.Integer(), nullable=False),
            sa.Column("upload_id", sa.Integer(), nullable=False),
            sa.Column("source_item_id", sa.String(length=80)),
            sa.Column("sku", sa.String(length=120), nullable=False),
            sa.Column("category", sa.String(length=120)),
            sa.Column("gender", sa.String(length=80)),
            sa.Column("discipline", sa.String(length=120)),
            sa.Column("group_1", sa.String(length=120)),
            sa.Column("group_2", sa.String(length=120)),
            sa.Column("group_3", sa.String(length=160)),
            sa.Column("price_list", sa.String(length=120)),
            sa.Column("retail_price", sa.Float()),
            sa.Column("days_since_last_sale", sa.Integer()),
            sa.Column("brand", sa.String(length=120)),
            sa.Column("description", sa.Text()),
            sa.Column("total_stock", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("source_row", sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint(["batch_id"], ["v2_excel_batches.id"]),
            sa.ForeignKeyConstraint(["upload_id"], ["v2_excel_uploads.id"]),
            sa.UniqueConstraint("batch_id", "sku", name="uq_v2_excel_catalog_batch_sku"),
        )
        for column in ("batch_id", "upload_id", "source_item_id", "sku"):
            op.create_index(f"ix_v2_excel_catalog_rows_{column}", "v2_excel_catalog_rows", [column])


def downgrade() -> None:
    if "v2_excel_catalog_rows" in sa.inspect(op.get_bind()).get_table_names():
        op.drop_table("v2_excel_catalog_rows")
    for table, names in (
        ("v2_excel_stock_rows", ["days_since_last_sale", "retail_price", "price_list", "group_3", "source_item_id"]),
        ("v2_excel_sale_rows", ["days_since_last_sale", "retail_price", "price_list", "group_3", "net_sales_amount", "returned_units", "gross_units_sold", "source_item_id"]),
        ("v2_excel_batches", ["accepted_by_id", "accepted_at", "accepted_revision", "f8_revision", "catalog_snapshot_at"]),
    ):
        existing = _columns(table)
        with op.batch_alter_table(table) as batch:
            for name in names:
                if name in existing:
                    batch.drop_column(name)
