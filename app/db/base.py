"""
Declarative base for all ORM models.

Every model in app/models/ inherits from this Base. Keeping it in
its own file (rather than defining it inside session.py or a model
file) avoids circular imports: models import Base from here, and
Alembic's env.py imports Base.metadata from here too, without
needing to import the session/engine machinery.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared declarative base class for all database models."""

    pass
