
"""add rider location fields

Revision ID: a06f58d485f3
Revises: 3c0b09aa1a2c
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a06f58d485f3"
down_revision: Union[str, Sequence[str], None] = "3c0b09aa1a2c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "riders",
        sa.Column("location_lat", sa.Float(), nullable=True),
    )
    op.add_column(
        "riders",
        sa.Column("location_lng", sa.Float(), nullable=True),
    )
    op.add_column(
        "riders",
        sa.Column(
            "location_updated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_check_constraint(
        "riders_location_lat_range",
        "riders",
        "location_lat IS NULL OR location_lat BETWEEN -85.05112878 AND 85.05112878",
    )

    op.create_check_constraint(
        "riders_location_lng_range",
        "riders",
        "location_lng IS NULL OR location_lng BETWEEN -180 AND 180",
    )

    op.create_check_constraint(
        "riders_location_coordinates_together",
        "riders",
        "(location_lat IS NULL AND location_lng IS NULL) OR "
        "(location_lat IS NOT NULL AND location_lng IS NOT NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(
        "riders_location_coordinates_together",
        "riders",
        type_="check",
    )
    op.drop_constraint(
        "riders_location_lng_range",
        "riders",
        type_="check",
    )
    op.drop_constraint(
        "riders_location_lat_range",
        "riders",
        type_="check",
    )

    op.drop_column("riders", "location_updated_at")
    op.drop_column("riders", "location_lng")
    op.drop_column("riders", "location_lat")
