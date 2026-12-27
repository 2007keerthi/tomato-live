
"""add assigned rider to orders

Revision ID: 58d6774fbab4
Revises: 54b7b6da4eb4
Create Date: 2026-12-23 22:53:09.200957
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "58d6774fbab4"
down_revision: Union[str, Sequence[str], None] = "54b7b6da4eb4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("assigned_rider_id", sa.Uuid(), nullable=True),
    )

    op.create_index(
        op.f("ix_orders_assigned_rider_id"),
        "orders",
        ["assigned_rider_id"],
        unique=False,
    )

    op.create_foreign_key(
        "fk_orders_assigned_rider_id_riders",
        "orders",
        "riders",
        ["assigned_rider_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_orders_assigned_rider_id_riders",
        "orders",
        type_="foreignkey",
    )

    op.drop_index(
        op.f("ix_orders_assigned_rider_id"),
        table_name="orders",
    )

    op.drop_column("orders", "assigned_rider_id")
