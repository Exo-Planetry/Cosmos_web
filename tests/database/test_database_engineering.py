"""Database engineering, migration, constraint, view, repository, and v1 API tests."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.core.config import DATABASE_URL
from app.db.database import SessionLocal, engine
from app.db.models import Planet
from app.repositories.catalog import ExoplanetRepository, MetadataRepository, SolarSystemRepository
from app.main import app
from scripts.seed_reference_data import seed_all

client = TestClient(app)


def test_alembic_at_head():
    with engine.connect() as conn:
        rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert rev == "a7d3e9f2c1b4"


def test_sqlite_pragmas_enabled():
    if not DATABASE_URL.startswith("sqlite"):
        pytest.skip("SQLite-specific PRAGMA test")
    with engine.connect() as conn:
        assert int(conn.execute(text("PRAGMA foreign_keys")).scalar()) == 1
        assert str(conn.execute(text("PRAGMA journal_mode")).scalar()).lower() == "wal"


def test_required_views_and_indexes_exist():
    insp = inspect(engine)
    views = set(insp.get_view_names())
    for v in (
        "v_exoplanet_catalog",
        "v_catalog_completeness",
        "v_atmospheric_coverage",
        "v_molecular_evidence_summary",
        "v_solar_system_summary",
        "v_data_freshness",
        "v_tess_disposition_summary",
    ):
        assert v in views

    p_idx = {ix["name"] for ix in insp.get_indexes("planets")}
    assert {"ix_planets_host_star", "ix_planets_eqt_flux", "ix_planets_radius_period"}.issubset(p_idx)
    t_idx = {ix["name"] for ix in insp.get_indexes("tess_candidates")}
    assert "ix_tess_disp_esi" in t_idx


def test_unique_constraint_rollback():
    dup_name = f"pytest-uniq-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(Planet(name=dup_name))
        db.commit()
    try:
        with SessionLocal() as db:
            db.add(Planet(name=dup_name))
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        with SessionLocal() as db:
            row = db.execute(text("SELECT id FROM planets WHERE name=:n"), {"n": dup_name}).fetchone()
            if row:
                db.execute(text("DELETE FROM planets WHERE id=:i"), {"i": row[0]})
                db.commit()


def test_reference_seeding_idempotent():
    c1 = seed_all()
    c2 = seed_all()
    assert c1 == c2
    assert len(MetadataRepository.detection_methods()) == 6
    assert len(MetadataRepository.molecules()) == 11
    assert len(MetadataRepository.ml_datasets()) == 3
    assert len(MetadataRepository.model_versions()) == 10


def test_keyset_pagination_non_overlapping():
    p1 = ExoplanetRepository.list_keyset(cursor_id=0, limit=25)
    assert len(p1["data"]) == 25 and p1["has_more"] is True and p1["next_cursor"] is not None
    p2 = ExoplanetRepository.list_keyset(cursor_id=p1["next_cursor"], limit=25)
    ids1 = {r["id"] for r in p1["data"]}
    ids2 = {r["id"] for r in p2["data"]}
    assert not (ids1 & ids2)


def test_solar_system_repository_moons():
    jup = SolarSystemRepository.get_body("Jupiter")
    assert jup is not None and jup["jpl_horizons_id"] == "599"
    moons = SolarSystemRepository.get_moons("Jupiter")
    moon_names = {m["name"] for m in moons}
    assert {"Io", "Europa", "Ganymede", "Callisto"}.issubset(moon_names)


def test_v1_catalog_and_metadata_endpoints():
    r_list = client.get("/api/v1/exoplanets?limit=10")
    assert r_list.status_code == 200 and len(r_list.json()["data"]) == 10

    r_det = client.get("/api/v1/exoplanets/TRAPPIST-1%20e")
    assert r_det.status_code == 200
    assert r_det.json()["data"]["host_star"] == "TRAPPIST-1"

    assert client.get("/api/v1/exoplanets/TRAPPIST-1%20e/stars").status_code == 200
    assert client.get("/api/v1/exoplanets/WASP-39%20b/spectra").json()["total"] >= 1
    assert client.get("/api/v1/exoplanets/WASP-39%20b/molecules").json()["total"] >= 1
    assert client.get("/api/v1/solar-system/bodies/599/moons").json()["total"] == 4
    assert client.get("/api/v1/solar-system/bodies/399/composition").status_code == 200
    assert client.get("/api/v1/solar-system/bodies/399/images").json()["total"] >= 1
    assert client.get("/api/v1/analytics/completeness").json()["data"]["total_planets"] >= 6488
    assert client.get("/api/v1/analytics/freshness").status_code == 200
    assert client.get("/api/v1/analytics/discoveries").status_code == 200
    assert len(client.get("/api/v1/reference/detection-methods").json()["data"]) == 6
    assert len(client.get("/api/v1/reference/molecules").json()["data"]) == 11
    assert client.get("/api/v1/data/versions").json()["total"] >= 12
    assert client.get("/api/v1/ml/datasets").json()["total"] == 3
    assert client.get("/api/v1/ml/models").json()["total"] == 10
