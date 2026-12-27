"""Tables that SQLAlchemy knows about. Alembic creates them."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
