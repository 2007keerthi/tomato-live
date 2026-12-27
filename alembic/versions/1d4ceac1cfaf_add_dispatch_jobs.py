
"""add dispatch jobs

Revision ID: 1d4ceac1cfaf
Revises: 58d6774fbab4
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "1d4ceac1cfaf"
down_revision: Union[str, Sequence[str], None] = "58d6774fbab4"
branch_labels = None
depends_on = None


dispatch_status = postgresql.ENUM(
    "pending",
    "processing",
    "completed",
    "failed",
    name="dispatchstatus",
    create_type=False,
)


def upgrade() -> None:
    dispatch_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "dispatch_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("status", dispatch_status, nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name="fk_dispatch_jobs_order_id_orders",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_dispatch_jobs_order_id",
        "dispatch_jobs",
        ["order_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_dispatch_jobs_order_id",
        table_name="dispatch_jobs",
    )

    op.drop_table("dispatch_jobs")

    dispatch_status.drop(op.get_bind(), checkfirst=True)
