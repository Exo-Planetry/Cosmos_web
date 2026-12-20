"""Add data engineering, star catalog, aliases, spectra, solar system, and asset tables.

Revision ID: 9c2f4b1a8d7e
Revises: 784e82c0aab5
Create Date: 2026-12-20 14:20:00.000000
"""

from typing import Sequence, Union
from alembic import op
from sqlalchemy import inspect

revision: str = "9c2f4b1a8d7e"
down_revision: Union[str, Sequence[str], None] = "784e82c0aab5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create new additive tables without modifying existing user or analysis tables."""
    from app.db.database import Base
    import app.db.models  # noqa: F401

    bind = op.get_bind()
    existing = set(inspect(bind).get_table_names())
    missing = [t for name, t in Base.metadata.tables.items() if name not in existing]
    if missing:
        Base.metadata.create_all(bind=bind, tables=missing)


def downgrade() -> None:
    """Drop only the additive data-engineering tables introduced in this revision."""
    from app.db.database import Base
    import app.db.models  # noqa: F401

    new_tables = [
        "image_assets",
        "solar_system_bodies",
        "molecular_evidence",
        "atmospheric_spectra",
        "object_aliases",
        "stars",
        "data_quality_results",
        "ingestion_runs",
        "data_sources",
    ]
    bind = op.get_bind()
    existing = set(inspect(bind).get_table_names())
    to_drop = [Base.metadata.tables[n] for n in new_tables if n in existing]
    if to_drop:
        Base.metadata.drop_all(bind=bind, tables=to_drop)
