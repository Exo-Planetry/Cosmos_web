import io
import uuid

import numpy as np
from fastapi.testclient import TestClient
from sqlalchemy import delete, inspect

from app.db.database import SessionLocal, engine, init_db
from app.db.models import AnalysisRun, Comment, ModelRun, Observation, User
from app.main import app
from app.science.analysis import analyze
from app.science.habitability import compute_esi, habitable_zone_bounds
from app.science.lensing import paczynski
from app.science.orbit import keplerian_rv
from app.science.transit_sim import simulate_transit_curve

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_pages():
    for p in ["/", "/explore", "/archive", "/discover", "/space", "/stars", "/analyze", "/ai", "/auth"]:
        assert client.get(p).status_code == 200


def test_unknown_api_returns_404():
    assert client.get("/api/does-not-exist").status_code == 404


def test_biosignature():
    r = client.post("/api/simulate/biosignature", json={"composition": {"O2": 0.21, "CH4": 2e-6, "H2O": 0.01}})
    assert r.status_code == 200 and "potential_biosignature_evidence" in r.json()


def test_lensing():
    r = client.post("/api/simulate/gravitational-lensing?mass_solar=1&lens_distance_pc=100&source_distance_pc=1000")
    assert r.status_code == 200 and r.json()["einstein_angle_mas"] > 0


def test_paczynski_curve_magnifies():
    vals = paczynski([-10.0, 0.0, 10.0], baseline=1.0, u0=0.2, t0=0.0, tE=10.0, blend=0.0)
    assert float(vals[1]) > 5.0 and float(vals[1]) > float(vals[0])


def test_analysis_custom():
    r = client.post(
        "/api/analysis",
        json={
            "target": "Synthetic Candidate",
            "data": {"pl_name": "Synthetic Candidate", "pl_rade": 1.1, "pl_masse": 1.2, "pl_eqt": 285, "pl_insol": 1.0},
        },
    )
    assert r.status_code == 200


def test_pagination():
    r = client.get("/api/planets?limit=5&offset=0")
    assert r.status_code == 200 and r.json()["status"] == "Success" and len(r.json()["data"]) <= 5


def test_transit_depth_units():
    # NASA Exoplanet Archive stores pl_trandep in percent (0.038% == 380 ppm)
    res = analyze("55 Cnc e-unit", {"data": {"pl_name": "55 Cnc e-unit", "pl_trandep": 0.038}})
    ppm = res["modules"]["transit"]["metrics"]["catalog_depth_ppm"]
    assert 370.0 <= ppm <= 390.0


def test_rv_minimum_mass_constant():
    t = np.linspace(0, 20000, 400)
    y = 12.46 * np.sin(2 * np.pi * t / 4332.59)
    res = keplerian_rv(t, y, 1.0)
    assert res["status"] == "Success"
    assert 0.8 <= res["planet_mass_mjup_estimate"] <= 1.2


def test_kopparapu_hz_and_esi():
    hz = habitable_zone_bounds(5778.0, 1.0)
    assert 0.72 <= hz["optimistic_inner_au"] <= 0.78
    assert 0.92 <= hz["conservative_inner_au"] <= 0.98
    assert 1.64 <= hz["conservative_outer_au"] <= 1.72
    assert 1.74 <= hz["optimistic_outer_au"] <= 1.82
    assert compute_esi(radius_earth=1.0, flux_earth=1.0, equilibrium_temp_k=255.0, mass_earth=1.0) == 1.0
    assert compute_esi(radius_earth=1.0) is None


def test_transit_simulator():
    sim = simulate_transit_curve(rp_rs=0.1, impact_param=0.0, u1=0.3, u2=0.2, planet_position_pct=50.0)
    assert sim["geometric_depth_percent"] == 1.0
    assert 1.0 <= sim["max_depth_percent"] <= 1.3


def test_pipeline_earth_and_reports():
    r = client.post(
        "/api/pipeline/run",
        json={
            "target": "Earth-Pytest",
            "method": "Transit",
            "data": {
                "stellar_radius": 1.0,
                "stellar_mass": 1.0,
                "stellar_teff": 5778,
                "orbital_distance": 1.0,
                "transit_depth": 84,
                "transit_period": 365.25,
            },
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert 240 <= body["properties"]["equilibrium_temperature_k"] <= 270
    assert 0.9 <= body["properties"]["radius_earth"] <= 1.1
    aid = body["analysis_id"]
    try:
        assert client.get(f"/api/analysis/{aid}/report").status_code == 200
        assert client.get(f"/api/analysis/{aid}/csv").status_code == 200
        pub = client.get(f"/api/analysis/{aid}/public").json()
        assert client.get(pub["public_url"]).status_code == 200
    finally:
        with SessionLocal() as db:
            db.execute(delete(ModelRun).where(ModelRun.analysis_id == aid))
            db.execute(delete(AnalysisRun).where(AnalysisRun.id == aid))
            db.commit()


def test_auth_role_lock_reset_and_comments():
    pr = client.post("/api/auth/password-reset/request", json={"email": "nobody@example.com"})
    assert pr.status_code == 200 and "reset_token" not in pr.json()

    email = f"pytest_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "display_name": "Pytest", "role": "admin"},
    )
    assert reg.status_code == 200
    data = reg.json()
    assert data["user"]["role"] == "researcher"
    assert "verification_token" not in data
    uid = data["user_id"]
    tok = data["token"]
    try:
        cm = client.post(
            "/api/comments",
            json={"target_name": "Kepler-22 b", "body": "Verified test comment"},
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert cm.status_code == 200 and cm.json()["status"] == "Success"
    finally:
        with SessionLocal() as db:
            db.execute(delete(Comment).where(Comment.user_id == uid))
            db.execute(delete(User).where(User.id == uid))
            db.commit()


def test_upload_csv_light_curve():
    csv_bytes = b"time,flux\n0.0,1.0\n0.5,1.0\n1.0,1.0\n1.5,0.99\n2.0,1.0\n2.5,1.0\n3.0,1.0\n3.5,0.99\n4.0,1.0\n4.5,1.0\n"
    fname = f"pytest_lc_{uuid.uuid4().hex[:6]}.csv"
    r = client.post("/api/upload", files={"file": (fname, io.BytesIO(csv_bytes), "text/csv")})
    assert r.status_code == 200
    try:
        assert r.json()["candidate_assessment"]["score"] >= 0
    finally:
        with SessionLocal() as db:
            db.execute(delete(Observation).where(Observation.target_name == fname))
            db.execute(delete(AnalysisRun).where(AnalysisRun.target_name == fname))
            db.commit()


def test_archive_and_space_tables():
    init_db()
    tables = set(inspect(engine).get_table_names())
    assert "external_cache" in tables and "tess_candidates" in tables
    assert client.get("/api/archive/query?table=users;drop").status_code == 400
    assert client.get("/api/archive/reference/direct_imaging").json()["total"] > 0
    assert client.get("/api/archive/reference/microlensing").json()["total"] > 0
    assert client.get("/api/archive/ephemeris/55%20Cnc%20e?count=3").status_code == 200
    assert client.get("/api/space/tess").status_code == 200
    assert client.get("/api/space/habitable-catalog?limit=5").status_code == 200
