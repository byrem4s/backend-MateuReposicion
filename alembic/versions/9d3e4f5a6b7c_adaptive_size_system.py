"""adaptive size system

Revision ID: 9d3e4f5a6b7c
Revises: 7ab8c9d0e1f2
Create Date: 2026-07-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9d3e4f5a6b7c"
down_revision: Union[str, Sequence[str], None] = "7ab8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for table in ("v2_excel_sale_rows", "v2_excel_stock_rows"):
        with op.batch_alter_table(table) as batch:
            batch.add_column(
                sa.Column(
                    "size_system",
                    sa.String(length=40),
                    nullable=True,
                )
            )


def downgrade() -> None:
    for table in ("v2_excel_stock_rows", "v2_excel_sale_rows"):
        with op.batch_alter_table(table) as batch:
            batch.drop_column("size_system")
