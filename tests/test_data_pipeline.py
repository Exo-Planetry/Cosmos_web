"""Comprehensive tests for COSMOS / HEES data engineering, science, ML, and API integration."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from pipelines.extract.safe_extractor import (
    is_html_or_error_payload,
    load_source_registry,
    validate_url_allowed,
)
from pipelines.feature_engineering.physics_features import (
    compute_density_g_cm3,
    compute_equilibrium_temp_k,
    compute_escape_velocity_km_s,
    compute_incident_flux_earth,
    compute_stellar_luminosity_solar,
    compute_surface_gravity_m_s2,
    compute_transit_depth_fraction,
    propagate_mc_physics,
)
from pipelines.transform.cleaning import clean_catalog_dataframe
from pipelines.transform.units import (
    bkjd_to_bjd,
    btjd_to_bjd,
    classify_mass_provenance,
    log_lum_to_solar,
    trandep_percent_to_fraction,
    trandep_percent_to_ppm,
    trandep_ppm_to_fraction,
)
from pipelines.validation.validator import validate_scientific_df

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


# --- Data Engineering Tests ---

def test_source_registry_valid():
    reg = load_source_registry()
    assert "allowed_domains" in reg and "sources" in reg
    assert "nasa_pscomppars" in reg["sources"]
    assert "nasa_tess_toi" in reg["sources"]
    assert "phl_hwc" in reg["sources"]


def test_url_allowlist_and_ssrf_blocking():
    allowed = load_source_registry()["allowed_domains"]
    validate_url_allowed("https://exoplanetarchive.ipac.caltech.edu/TAP/sync", allowed)
    with pytest.raises(ValueError):
        validate_url_allowed("http://exoplanetarchive.ipac.caltech.edu/TAP/sync", allowed)
    with pytest.raises(ValueError):
        validate_url_allowed("https://169.254.169.254/latest/meta-data/", allowed)
    with pytest.raises(ValueError):
        validate_url_allowed("https://evil.example.com/data.csv", allowed)


def test_html_and_votable_error_detection():
    assert is_html_or_error_payload(b"<!DOCTYPE html><html>Error</html>", "text/html") is not None
    assert is_html_or_error_payload(b"<VOTABLE><INFO name='QUERY_STATUS' value='ERROR'/></VOTABLE>", "text/xml") is not None
    assert is_html_or_error_payload(b"pl_name,hostname\nEarth,Sun\n", "text/csv") is None


def test_cleaning_preserves_nulls_and_removes_exact_dupes():
    df = pd.DataFrame({
        "pl_name": [" Planet A ", " Planet A ", "Planet B"],
        "pl_rade": [1.0, 1.0, float("inf")],
        "pl_masse": [None, None, 2.5],
    })
    cleaned, rep = clean_catalog_dataframe(df, text_columns={"pl_name"})
    assert rep["exact_duplicates_removed"] == 1
    assert rep["inf_values_replaced_with_null"] == 1
    assert pd.isna(cleaned.loc[0, "pl_masse"])
    assert pd.isna(cleaned.loc[1, "pl_rade"])
    assert cleaned.loc[0, "pl_name"] == "Planet A"


def test_unit_conversions_and_time_systems():
    assert math.isclose(log_lum_to_solar(0.0), 1.0)
    assert math.isclose(log_lum_to_solar(2.0), 100.0)
    assert math.isclose(trandep_percent_to_fraction(0.038), 0.00038)
    assert math.isclose(trandep_percent_to_ppm(0.038), 380.0)
    assert math.isclose(trandep_ppm_to_fraction(380.0), 0.00038)
    assert math.isclose(bkjd_to_bjd(100.0), 2454933.0)
    assert math.isclose(btjd_to_bjd(100.0), 2457100.0)
    assert classify_mass_provenance("Mass") == "true_mass"
    assert classify_mass_provenance("Msini") == "minimum_mass_msini"


def test_validator_keeps_negative_astronomical_quantities():
    df = pd.DataFrame({
        "pl_name": ["ValidPlanet", "", "BadSky"],
        "pl_rade": [1.2, 1.0, 1.0],
        "st_met": [-0.45, 0.0, 0.1],
        "rv": [-15.2, 0.0, 5.0],
        "ra": [120.5, 10.0, 400.0],
        "dec": [-45.0, 0.0, 10.0],
    })
    valid, quar, res = validate_scientific_df(
        df, "unit_test", required_columns=["pl_name"], primary_key_cols=["pl_name"], save_quarantine=False
    )
    assert len(valid) == 1
    assert valid.loc[0, "pl_name"] == "ValidPlanet"
    assert valid.loc[0, "st_met"] == -0.45
    assert valid.loc[0, "rv"] == -15.2
    assert len(quar) == 2
    assert res.rows_quarantined == 2


# --- Scientific Tests ---

def test_earth_physics_benchmarks():
    assert 5.45 <= compute_density_g_cm3(1.0, 1.0) <= 5.55
    assert 9.75 <= compute_surface_gravity_m_s2(1.0, 1.0) <= 9.85
    assert 11.1 <= compute_escape_velocity_km_s(1.0, 1.0) <= 11.25
    lum = compute_stellar_luminosity_solar(1.0, 5772.0)
    assert 0.99 <= lum <= 1.01
    assert 0.99 <= compute_incident_flux_earth(1.0, 1.0) <= 1.01
    teq = compute_equilibrium_temp_k(5772.0, 1.0, 1.0, bond_albedo=0.30)
    assert 250.0 <= teq <= 260.0
    depth_ppm = compute_transit_depth_fraction(1.0, 1.0) * 1e6
    assert 80.0 <= depth_ppm <= 88.0


def test_mc_uncertainty_propagation_reproducible():
    r1 = propagate_mc_physics(1.0, 0.05, 1.0, 0.02, n_samples=500, seed=42)
    r2 = propagate_mc_physics(1.0, 0.05, 1.0, 0.02, n_samples=500, seed=42)
    assert r1 == r2
    assert r1["status"] == "ok"
    assert 9.0 <= r1["surface_gravity_m_s2"]["median"] <= 10.6


# --- ML Leakage & Registry Tests ---

def test_kepler_ml_dataset_no_leakage():
    ds_dir = ROOT / "data" / "training" / "kepler_koi_v1"
    if not ds_dir.exists():
        pytest.skip("kepler_koi_v1 not yet prepared")
    manifest = json.loads((ds_dir / "manifest.json").read_text(encoding="utf-8"))
    for bad in manifest["excluded_leakage_columns"]:
        assert bad not in manifest["feature_columns"]
    tr = pd.read_csv(ds_dir / "train.csv")
    va = pd.read_csv(ds_dir / "val.csv")
    te = pd.read_csv(ds_dir / "test.csv")
    assert not (set(tr["kepid"]) & set(va["kepid"]))
    assert not (set(tr["kepid"]) & set(te["kepid"]))
    assert not (set(va["kepid"]) & set(te["kepid"]))


def test_model_registry_honest_statuses():
    reg = json.loads((ROOT / "models" / "registry.json").read_text(encoding="utf-8"))
    valid_statuses = {"research", "training", "validated", "approved", "deprecated", "failed"}
    by_name = {m["name"]: m for m in reg}
    for m in reg:
        assert m["status"] in valid_statuses
    for research_name in ("transit-cnn-transformer", "spectral-autoencoder", "multimodal-assessor", "physics-informed-network"):
        assert by_name[research_name]["status"] == "research"


# --- API & Security Integration Tests ---

def test_sync_endpoints_require_auth():
    assert client.post("/api/space/catalog/sync").status_code == 401
    assert client.post("/api/space/tess/sync").status_code == 401


def test_v1_governance_and_catalog_endpoints():
    st = client.get("/api/v1/data/status")
    assert st.status_code == 200
    counts = st.json()["table_counts"]
    assert counts["planets"] >= 6000
    assert counts["stars"] >= 5000
    assert counts["tess_candidates"] >= 8000
    assert counts["object_aliases"] >= 40000
    assert counts["atmospheric_spectra"] >= 1000
    assert counts["solar_system_bodies"] >= 20

    assert client.get("/api/v1/data/sources").status_code == 200
    assert client.get("/api/v1/data/quality").status_code == 200
    assert client.get("/api/v1/data/ingestion-runs").status_code == 200
    assert client.get("/api/v1/analytics/summary").status_code == 200
    assert client.get("/api/v1/stars?limit=5").json()["total"] >= 5000
    assert client.get("/api/v1/aliases/Kepler-22%20b").json()["status"] == "Success"
    assert client.get("/api/v1/spectra?planet=WASP-39&limit=5").json()["total"] >= 1
    assert client.get("/api/v1/molecular-evidence?planet=WASP-39%20b").json()["total"] >= 1

    # Verify retrograde rotation & solar vs sidereal day distinction for Venus
    bodies = client.get("/api/v1/solar-system/bodies?body_type=planet").json()["data"]
    venus = next(b for b in bodies if b["name"] == "Venus")
    assert venus["sidereal_rotation_hours"] < 0
    assert venus["solar_day_hours"] > 0

    imgs = client.get("/api/v1/assets/images").json()["data"]
    assert any(i["is_artist_concept"] for i in imgs)
    assert any(not i["is_artist_concept"] for i in imgs)


def test_local_spectra_fallback_works():
    res = client.get("/api/archive/spectra/WASP-39%20b")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "Success"
    assert len(body["data"]) >= 1
