import csv
import math
import uuid
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from app.services.nasa import search_target
from app.science.transit import analyze_transit
from app.science.orbit import keplerian_rv, planet_physics
from app.science.imaging import analyze_imaging
from app.science.atmosphere import analyze_atmosphere, spectral_anomaly
from app.science.habitability import assess_habitability
from app.science.physics import similarity


def _num(v):
    if v in (None, "") or isinstance(v, bool):
        return None
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def _load_uploaded_file(file_path: str) -> dict:
    """Parse uploaded CSV or FITS observation files into light_curve/time/target dicts."""
    p = Path(file_path)
    if not p.exists():
        raise ValueError("Uploaded file not found on server")
    ext = p.suffix.lower()
    extracted: dict = {}

    if ext == ".csv":
        with p.open(newline="", encoding="utf-8", errors="ignore") as f:
            rows = list(csv.DictReader(f))
        if not rows:
            raise ValueError("Uploaded CSV file is empty")
        keys = {k.lower().strip(): k for k in rows[0].keys() if k}
        # Light curve columns
        time_col = next((keys[c] for c in ("time", "bjd", "jd", "mjd", "t") if c in keys), None)
        flux_col = next((keys[c] for c in ("flux", "pdcsap_flux", "sap_flux", "mag", "y") if c in keys), None)
        rv_col = next((keys[c] for c in ("rv", "radial_velocity", "vel", "velocity") if c in keys), None)
        if flux_col:
            t_vals, f_vals = [], []
            for r in rows:
                fv = _num(r.get(flux_col))
                if fv is not None:
                    f_vals.append(fv)
                    tv = _num(r.get(time_col)) if time_col else float(len(t_vals))
                    t_vals.append(tv if tv is not None else float(len(t_vals)))
            if f_vals:
                extracted["light_curve"] = f_vals
                extracted["time"] = t_vals
        if rv_col:
            rv_vals, rvt_vals = [], []
            for r in rows:
                rvv = _num(r.get(rv_col))
                if rvv is not None:
                    rv_vals.append(rvv)
                    tv = _num(r.get(time_col)) if time_col else float(len(rvt_vals))
                    rvt_vals.append(tv if tv is not None else float(len(rvt_vals)))
            if rv_vals:
                extracted["rv"] = rv_vals
                extracted["rv_time"] = rvt_vals
        # If tabular catalog row, extract known planetary parameters
        if not extracted and any(c in keys for c in ("pl_name", "pl_rade", "pl_orbper", "pl_trandep", "pl_masse")):
            extracted["data"] = {k: v for k, v in rows[0].items() if v not in (None, "")}
        if not extracted:
            raise ValueError("CSV must contain flux/time, rv/time, or exoplanet parameter columns")
        return extracted

    if ext in {".fits", ".fit", ".fz"}:
        try:
            from astropy.io import fits
        except ImportError as exc:
            raise ValueError("Astropy is required on the server to parse FITS files") from exc
        with fits.open(p) as hdul:
            for hdu in hdul:
                if getattr(hdu, "data", None) is None:
                    continue
                names = getattr(hdu.data, "names", None)
                if names:
                    lower = {n.lower(): n for n in names}
                    flux_col = next((lower[c] for c in ("pdcsap_flux", "sap_flux", "flux") if c in lower), None)
                    time_col = next((lower[c] for c in ("time", "bjd", "mjd") if c in lower), None)
                    if flux_col:
                        arr = np.asarray(hdu.data[flux_col], dtype=float)
                        t_arr = np.asarray(hdu.data[time_col], dtype=float) if time_col else np.arange(arr.size, dtype=float)
                        mask = np.isfinite(arr) & np.isfinite(t_arr)
                        extracted["light_curve"] = arr[mask].tolist()
                        extracted["time"] = t_arr[mask].tolist()
                        return extracted
                else:
                    arr = np.asarray(hdu.data, dtype=float).ravel()
                    arr = arr[np.isfinite(arr)]
                    if arr.size >= 8:
                        extracted["imaging"] = arr[:5000].tolist()
                        return extracted
        raise ValueError("No valid light curve or image data found in FITS file")

    raise ValueError(f"Unsupported file extension: {ext}")


def _density_consistency(density: float, mass_earth: float | None, radius_earth: float | None) -> float:
    """Regime-aware bulk density consistency (avoids penalizing valid gas/ice giants)."""
    if density <= 0 or not math.isfinite(density):
        return 0.0
    if (mass_earth is not None and mass_earth >= 50) or (radius_earth is not None and radius_earth >= 6):
        # Gas giant regime ~0.3 - 3.0 g/cm^3
        return float(np.clip(1.0 - max(0.0, abs(density - 1.33) - 0.8) / 4.0, 0.0, 1.0))
    if (radius_earth is not None and radius_earth >= 2.0) or (mass_earth is not None and mass_earth >= 10):
        # Sub-Neptune / ice giant regime ~1.0 - 4.0 g/cm^3
        return float(np.clip(1.0 - max(0.0, abs(density - 2.2) - 1.0) / 5.0, 0.0, 1.0))
    # Rocky regime ~3.0 - 8.0 g/cm^3
    return float(np.clip(1.0 - max(0.0, abs(density - 5.51) - 1.5) / 10.0, 0.0, 1.0))


def analyze(target_name: str, payload: dict) -> dict:
    payload = dict(payload or {})
    source = "User supplied"

    if payload.get("file_path"):
        parsed = _load_uploaded_file(payload["file_path"])
        for k, v in parsed.items():
            payload.setdefault(k, v)
        source = f"Uploaded file ({target_name})"

    target = payload.get("data") if isinstance(payload.get("data"), dict) else None
    if not target:
        if not payload.get("file_path"):
            lookup = search_target(target_name)
            if lookup.get("status") == "Success":
                target = lookup["data"]
                source = lookup.get("source", "NASA")
        if not target:
            target = {
                k: payload.get(k)
                for k in (
                    "pl_orbper",
                    "pl_rade",
                    "pl_masse",
                    "pl_eqt",
                    "pl_insol",
                    "pl_orbeccen",
                    "pl_orbincl",
                    "pl_trandep",
                    "pl_trandur",
                    "pl_orbsmax",
                    "st_lum",
                    "st_teff",
                    "st_mass",
                )
                if payload.get(k) is not None
            }
            if not target and not any(payload.get(k) for k in ("light_curve", "rv", "imaging", "atmosphere", "spectrum")):
                raise ValueError("Target data unavailable")

    modules = {}
    evidence = {}

    if payload.get("light_curve"):
        modules["transit"] = analyze_transit(payload["light_curve"], payload.get("time"))
        evidence["transit"] = modules["transit"]["candidate_support"]
    else:
        depth_pct = _num(target.get("pl_trandep"))
        if depth_pct is not None and depth_pct >= 0:
            # NASA Exoplanet Archive stores pl_trandep in PERCENT (%), not fraction
            depth_fraction = depth_pct / 100.0
            depth_ppm = depth_pct * 1e4
            support = float(np.clip(depth_fraction / 0.01, 0.0, 1.0))
            modules["transit"] = {
                "status": "Success",
                "method": "Catalog transit evidence",
                "candidate_support": round(support, 4),
                "metrics": {
                    "catalog_depth_percent": depth_pct,
                    "catalog_depth_fraction": depth_fraction,
                    "catalog_depth_ppm": round(depth_ppm, 1),
                },
                "data_status": "Catalogued; not a new detection",
            }
            evidence["transit"] = support

    st_mass = _num(target.get("st_mass"))
    st_mass_safe = st_mass if st_mass is not None and st_mass > 0 else 1.0

    if payload.get("rv"):
        modules["radial_velocity"] = keplerian_rv(
            payload.get("rv_time") or list(range(len(payload["rv"]))),
            payload["rv"],
            st_mass_safe,
        )
        evidence["radial_velocity"] = modules["radial_velocity"]["candidate_support"]

    if payload.get("imaging"):
        modules["direct_imaging"] = analyze_imaging(payload["imaging"])
        evidence["direct_imaging"] = modules["direct_imaging"]["candidate_support"]

    if payload.get("atmosphere"):
        modules["atmosphere"] = analyze_atmosphere(payload["atmosphere"])
        evidence["atmosphere"] = modules["atmosphere"]["potential_biosignature_evidence"]

    if payload.get("spectrum"):
        modules["spectral_anomaly"] = spectral_anomaly(payload["spectrum"])
        evidence["spectral_anomaly"] = modules["spectral_anomaly"]["candidate_support"]

    rade = _num(target.get("pl_rade"))
    masse = _num(target.get("pl_masse"))
    orbper = _num(target.get("pl_orbper"))
    modules["planet_physics"] = planet_physics(rade, masse, orbper, st_mass_safe)
    modules["habitability"] = assess_habitability(target)
    modules["similarity"] = similarity(target)

    dens = modules["planet_physics"].get("density_g_cm3")
    if dens is not None:
        evidence["physical_consistency"] = _density_consistency(dens, masse, rade)

    finite_evidence = [float(v) for v in evidence.values() if v is not None and math.isfinite(float(v))]
    if not finite_evidence:
        evidence["data_quality"] = 0.35
        finite_evidence = [0.35]

    score = float(np.clip(np.mean(finite_evidence), 0.0, 1.0))
    spread = float(np.std(finite_evidence)) if len(finite_evidence) > 1 else max(0.05, (1.0 - score) * 0.5)
    fp = float(np.clip(1.0 - score, 0.0, 1.0))
    label = (
        "Strong candidate evidence"
        if score >= 0.8
        else "Promising candidate — validation required"
        if score >= 0.6
        else "Possible candidate — more evidence needed"
        if score >= 0.4
        else "Insufficient evidence"
    )
    return {
        "status": "Success",
        "version": "5.1.0",
        "target_name": target.get("pl_name", target_name),
        "target_data": target,
        "data_source": source,
        "candidate_assessment": {
            "score": round(score * 100, 1),
            "label": label,
            "false_positive_risk": round(fp * 100, 1),
            "uncertainty": round(max(0.02, min(spread, 1.0)), 4),
            "not_confirmation": True,
        },
        "evidence_fusion": {k: round(float(v), 4) for k, v in evidence.items() if math.isfinite(float(v))},
        "modules": modules,
        "provenance": {
            "analysis_id": uuid.uuid4().hex,
            "pipeline_version": "COSMOS-5.1",
            "model_status": "research baselines; no fabricated training metrics",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "data_status": "Observed/catalogued/derived/simulated status retained per module",
        },
        "research_mode": {
            "enabled": False,
            "artifacts": ["raw inputs", "processed series", "fit parameters", "residuals", "model explanation", "provenance"],
        },
    }
