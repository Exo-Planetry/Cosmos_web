"""Initial migration

Revision ID: 784e82c0aab5
Revises:
Create Date: 2026-09-20 22:24:19.733074
"""

from typing import Sequence, Union
from alembic import op
from sqlalchemy import inspect

revision: str = "784e82c0aab5"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create all COSMOS schema tables if they do not already exist."""
    from app.db.database import Base
    import app.db.models  # noqa: F401

    bind = op.get_bind()
    existing = set(inspect(bind).get_table_names())
    missing = [t for name, t in Base.metadata.tables.items() if name not in existing]
    if missing:
        Base.metadata.create_all(bind=bind, tables=missing)


def downgrade() -> None:
    """Drop COSMOS schema tables."""
    from app.db.database import Base
    import app.db.models  # noqa: F401

    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
