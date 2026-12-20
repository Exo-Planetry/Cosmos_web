"""Add reference tables, composite indexes, and analytical SQL views.

Revision ID: a7d3e9f2c1b4
Revises: 9c2f4b1a8d7e
Create Date: 2026-12-20 14:25:00.000000
"""

from typing import Sequence, Union
from alembic import op
from sqlalchemy import inspect, text

revision: str = "a7d3e9f2c1b4"
down_revision: Union[str, Sequence[str], None] = "9c2f4b1a8d7e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_INDEXES = [
    ("ix_planets_host_star", "planets", "host_star"),
    ("ix_planets_eqt_flux", "planets", "equilibrium_temp_k, stellar_flux"),
    ("ix_planets_radius_period", "planets", "radius_earth, orbital_period_days"),
    ("ix_analysis_runs_user_created", "analysis_runs", "user_id, created_at"),
    ("ix_tess_disp_esi", "tess_candidates", "disposition, esi_score"),
    ("ix_object_aliases_canon_sys", "object_aliases", "canonical_name, id_system"),
    ("ix_spectra_planet_type", "atmospheric_spectra", "planet_name, spec_type"),
]

VIEWS = {
    "v_exoplanet_catalog": """
        CREATE VIEW v_exoplanet_catalog AS
        SELECT
            p.id,
            p.name AS canonical_name,
            p.host_star,
            p.radius_earth,
            p.mass_earth,
            p.orbital_period_days,
            p.equilibrium_temp_k,
            p.stellar_flux,
            p.source,
            s.spectral_type,
            s.st_teff_k,
            s.st_rad_solar,
            s.st_mass_solar,
            s.sy_dist_pc
        FROM planets p
        LEFT JOIN stars s ON s.hostname = p.host_star
    """,
    "v_catalog_completeness": """
        CREATE VIEW v_catalog_completeness AS
        SELECT
            COUNT(*) AS total_planets,
            COUNT(host_star) AS known_host_star,
            COUNT(radius_earth) AS known_radius_earth,
            COUNT(mass_earth) AS known_mass_earth,
            COUNT(orbital_period_days) AS known_orbital_period,
            COUNT(equilibrium_temp_k) AS known_equilibrium_temp,
            COUNT(stellar_flux) AS known_stellar_flux
        FROM planets
    """,
    "v_atmospheric_coverage": """
        CREATE VIEW v_atmospheric_coverage AS
        SELECT
            spec_type,
            COUNT(*) AS spectrum_count,
            COUNT(DISTINCT planet_name) AS unique_planets,
            MIN(min_wavelength_um) AS min_wavelength_um,
            MAX(max_wavelength_um) AS max_wavelength_um
        FROM atmospheric_spectra
        GROUP BY spec_type
    """,
    "v_molecular_evidence_summary": """
        CREATE VIEW v_molecular_evidence_summary AS
        SELECT
            molecule,
            evidence_status,
            COUNT(*) AS record_count,
            COUNT(DISTINCT planet_name) AS unique_planets
        FROM molecular_evidence
        GROUP BY molecule, evidence_status
    """,
    "v_solar_system_summary": """
        CREATE VIEW v_solar_system_summary AS
        SELECT
            body_type,
            COUNT(*) AS body_count,
            SUM(known_moons_snapshot) AS known_moons_sum,
            AVG(density_g_cm3) AS avg_density_g_cm3,
            AVG(surface_gravity_m_s2) AS avg_surface_gravity_m_s2
        FROM solar_system_bodies
        GROUP BY body_type
    """,
    "v_data_freshness": """
        CREATE VIEW v_data_freshness AS
        SELECT
            ds.source_id,
            ds.provider,
            ds.module,
            ds.source_type,
            ds.refresh_hours,
            ds.last_status,
            ds.dataset_version,
            ds.last_refreshed_at,
            MAX(dv.retrieved_at) AS latest_valid_version_at
        FROM data_sources ds
        LEFT JOIN dataset_versions dv
            ON dv.source_id = ds.source_id
           AND dv.validation_status = 'valid'
        GROUP BY
            ds.source_id,
            ds.provider,
            ds.module,
            ds.source_type,
            ds.refresh_hours,
            ds.last_status,
            ds.dataset_version,
            ds.last_refreshed_at
    """,
    "v_tess_disposition_summary": """
        CREATE VIEW v_tess_disposition_summary AS
        SELECT
            COALESCE(disposition, 'UNKNOWN') AS disposition,
            COUNT(*) AS candidate_count,
            AVG(radius_earth) AS avg_radius_earth,
            MAX(esi_score) AS max_esi_score
        FROM tess_candidates
        GROUP BY COALESCE(disposition, 'UNKNOWN')
    """,
}


def upgrade() -> None:
    from app.db.database import Base
    import app.db.models  # noqa: F401

    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = set(insp.get_table_names())
    missing = [t for name, t in Base.metadata.tables.items() if name not in existing_tables]
    if missing:
        Base.metadata.create_all(bind=bind, tables=missing)

    # Add targeted composite indexes safely if not already present
    existing_tables = set(inspect(bind).get_table_names())
    for ix_name, tbl, cols in NEW_INDEXES:
        if tbl not in existing_tables:
            continue
        existing_ix = {ix["name"] for ix in inspect(bind).get_indexes(tbl)}
        if ix_name not in existing_ix:
            bind.execute(text(f'CREATE INDEX IF NOT EXISTS "{ix_name}" ON "{tbl}" ({cols})'))

    # Recreate analytical views cleanly
    for v_name, ddl in VIEWS.items():
        bind.execute(text(f'DROP VIEW IF EXISTS "{v_name}"'))
        bind.execute(text(ddl))


def downgrade() -> None:
    from app.db.database import Base
    import app.db.models  # noqa: F401

    bind = op.get_bind()
    for v_name in VIEWS:
        bind.execute(text(f'DROP VIEW IF EXISTS "{v_name}"'))
    for ix_name, _, _ in NEW_INDEXES:
        bind.execute(text(f'DROP INDEX IF EXISTS "{ix_name}"'))
    new_tables = ["model_versions", "ml_datasets", "dataset_versions", "molecules", "detection_methods"]
    existing = set(inspect(bind).get_table_names())
    to_drop = [Base.metadata.tables[n] for n in new_tables if n in existing]
    if to_drop:
        Base.metadata.drop_all(bind=bind, tables=to_drop)
