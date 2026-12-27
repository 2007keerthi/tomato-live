
"""Create users, restaurants, and riders.

Revision ID: 001_users
Revises:
Create Date: 2026-12-22
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "001_users"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    user_role = postgresql.ENUM(
        "customer",
        "restaurant",
        "rider",
        "admin",
        name="user_role",
        create_type=False,
    )

    user_role.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("role", user_role, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), unique=True),
        sa.Column("password_hash", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_table(
        "restaurants",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            primary_key=True,
        ),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column(
            "prep_minutes",
            sa.Integer(),
            nullable=False,
            server_default="15",
        ),
        sa.CheckConstraint(
            "lat BETWEEN -90 AND 90",
            name="restaurants_lat_range",
        ),
        sa.CheckConstraint(
            "lng BETWEEN -180 AND 180",
            name="restaurants_lng_range",
        ),
    )

    op.create_table(
        "riders",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            primary_key=True,
        ),
        sa.Column(
            "capacity",
            sa.Integer(),
            nullable=False,
            server_default="2",
        ),
        sa.Column(
            "slots_used",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.CheckConstraint(
            "capacity > 0",
            name="riders_capacity_positive",
        ),
        sa.CheckConstraint(
            "slots_used BETWEEN 0 AND capacity",
            name="rider_within_capacity",
        ),
    )


def downgrade() -> None:
    op.drop_table("riders")
    op.drop_table("restaurants")
    op.drop_table("users")

    user_role = postgresql.ENUM(
        "customer",
        "restaurant",
        "rider",
        "admin",
        name="user_role",
        create_type=False,
    )

    user_role.drop(op.get_bind(), checkfirst=True)
