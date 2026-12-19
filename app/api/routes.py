import asyncio
import logging
import math
import secrets
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Optional

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response

from app.core.config import APP_VERSION, MAX_UPLOAD_BYTES
from app.core.limits import check_rate_limit
from app.core.security import (
    create_token,
    current_user,
    hash_password,
    require_role,
    require_user,
    verify_password,
)
from app.db import repository as repo
from app.db.database import SessionLocal
from app.db.models import Planet
from app.ml.active_learning import uncertainty_priority
from app.ml.anomaly import CandidateAnomalyDetector
from app.ml.model_registry import list_models
from app.ml.uncertainty import bootstrap_mean
from app.schemas.api import (
    AlertRequest,
    AnalysisRequest,
    AtmosphereRequest,
    CommentRequest,
    CompareRequest,
    LoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    PipelineRequest,
    RegisterRequest,
    SaveTargetRequest,
    SimulationRequest,
)
from app.science.analysis import analyze
from app.science.atmosphere import analyze_atmosphere
from app.science.habitability import habitable_zone_bounds
from app.science.imaging import analyze_imaging
from app.science.lensing import einstein_angle
from app.science.orbit import keplerian_rv, planet_physics
from app.science.transit import analyze_transit
from app.services.nasa import (
    get_all_targets_async,
    known_targets,
    mast_search_async,
    search_target_async,
)
from app.services.report import render_pdf, render_report

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")

RSUN_IN_AU = 0.00465047


def _uid(request: Request) -> Optional[str]:
    u = current_user(request)
    return u.get("sub") if u else None


def _num(v) -> Optional[float]:
    if v in (None, "") or isinstance(v, bool):
        return None
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def _assert_analysis_access(rec: dict, request: Request):
    owner_id = rec.get("user_id")
    if owner_id is None:
        return
    u = current_user(request)
    if not u or (u.get("sub") != owner_id and u.get("role") != "admin"):
        raise HTTPException(status_code=403, detail="Forbidden")


@router.get("/health")
async def health():
    return {"status": "ok", "service": "COSMOS", "version": APP_VERSION}


@router.post("/auth/register")
def register(req: RegisterRequest, request: Request):
    check_rate_limit(request, limit=20)
    if repo.user_by_email(req.email):
        raise HTTPException(409, "Email already registered")
    # Never accept client-supplied roles; self-signup is always 'researcher'
    u = repo.ensure_user(req.email, hash_password(req.password), req.display_name, "researcher")
    verification = secrets.token_urlsafe(24)
    repo.set_verification_token(u.id, verification)
    logger.info("Created user %s (verification email provider not configured)", u.id)
    return {
        "status": "Success",
        "user_id": u.id,
        "token": create_token(u.id, u.role),
        "user": {"id": u.id, "email": u.email, "display_name": u.display_name, "role": u.role},
    }


@router.post("/auth/login")
def login(req: LoginRequest, request: Request):
    check_rate_limit(request, limit=30)
    u = repo.user_by_email(req.email)
    if not u or not verify_password(req.password, u.password_hash):
        raise HTTPException(401, "Invalid email or password")
    return {
        "status": "Success",
        "token": create_token(u.id, u.role),
        "user": {"id": u.id, "email": u.email, "display_name": u.display_name, "role": u.role},
    }


@router.get("/auth/me")
def me(request: Request):
    u = require_user(request)
    row = repo.user_by_id(u["sub"])
    if not row:
        raise HTTPException(404, "User account no longer exists")
    return {"id": row.id, "email": row.email, "display_name": row.display_name, "role": row.role}


@router.post("/auth/verify/{token}")
def verify(token: str, request: Request):
    check_rate_limit(request, limit=20)
    if not repo.verify_user_token(token):
        raise HTTPException(400, "Invalid verification token")
    return {"status": "Success", "message": "Email verified"}


@router.post("/auth/password-reset/request")
def reset_request(req: PasswordResetRequest, request: Request):
    check_rate_limit(request, limit=10)
    token = secrets.token_urlsafe(24)
    ok = repo.set_reset_token(req.email, token)
    if ok:
        logger.info("Password reset requested for %s (email delivery not configured)", req.email)
    # Constant generic response prevents account enumeration and never leaks reset tokens
    return {
        "status": "Success",
        "message": "If an account with that email exists, reset instructions have been queued.",
    }


@router.post("/auth/password-reset/{token}")
def reset(token: str, req: PasswordResetConfirmRequest, request: Request):
    check_rate_limit(request, limit=15)
    if not repo.reset_password(token, hash_password(req.password)):
        raise HTTPException(400, "Invalid reset token")
    return {"status": "Success", "message": "Password reset"}


@router.get("/targets")
async def targets(query: Optional[str] = None, limit: int = 20, offset: int = 0):
    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)
    if query:
        return await search_target_async(query)
    curated = known_targets()
    return {
        "status": "Success",
        "data": curated[offset : offset + limit],
        "total": len(curated),
        "limit": limit,
        "offset": offset,
        "source": "COSMOS curated catalog",
    }


@router.get("/targets/{name:path}")
async def target(name: str):
    result = await search_target_async(name)
    if result.get("status") != "Success":
        raise HTTPException(404, result.get("message", "Target not found"))
    await asyncio.to_thread(repo.upsert_planet, result["data"], result.get("source", "NASA"))
    return result


@router.get("/mast/{target_name:path}")
async def mast(target_name: str):
    return await mast_search_async(target_name)


@router.post("/analysis")
async def create_analysis(req: AnalysisRequest, request: Request):
    check_rate_limit(request)
    user = _uid(request)
    target_name = req.target or (req.data or {}).get("pl_name") or "Custom Target"
    payload = req.model_dump(exclude_none=True)
    try:
        result = await asyncio.to_thread(analyze, target_name, payload)
        result["ml_screening"] = await asyncio.to_thread(
            CandidateAnomalyDetector().score, result.get("target_data", {})
        )
        aid = await asyncio.to_thread(repo.save_analysis, target_name, result, user)
        result["provenance"]["analysis_id"] = aid
        await asyncio.to_thread(repo.save_model_run, aid, "cosmos-evidence-baseline", "1.1.0", {})
        await asyncio.to_thread(
            repo.save_observation,
            target_name,
            result.get("data_source", "COSMOS"),
            "multi-method",
            "Catalogued" if "NASA" in result.get("data_source", "") else "User supplied",
            result.get("provenance", {}),
        )
        if user:
            await asyncio.to_thread(repo.log_activity, user, "analysis_created", target_name)
        return result
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception:
        logger.exception("Analysis failed for target %s", target_name)
        raise HTTPException(500, "Analysis failed due to an internal error")


@router.get("/analysis")
async def analyses(request: Request, limit: int = 20, offset: int = 0):
    u = require_user(request)
    uid = u.get("sub")
    scoped_uid = None if u.get("role") == "admin" else uid
    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)
    return {
        "status": "Success",
        "data": await asyncio.to_thread(repo.recent_analyses, scoped_uid, limit, offset),
        "total": await asyncio.to_thread(repo.count_analyses, scoped_uid),
        "limit": limit,
        "offset": offset,
    }


@router.get("/analysis/{aid}")
async def analysis(aid: str, request: Request):
    rec = await asyncio.to_thread(repo.get_analysis_record, aid)
    if not rec:
        raise HTTPException(404, "Analysis not found")
    _assert_analysis_access(rec, request)
    return rec["result"]


@router.get("/analysis/{aid}/report", response_class=HTMLResponse)
async def report(aid: str, request: Request):
    rec = await asyncio.to_thread(repo.get_analysis_record, aid)
    if not rec:
        raise HTTPException(404, "Analysis not found")
    _assert_analysis_access(rec, request)
    return HTMLResponse(render_report(rec["result"]))


@router.post("/upload")
async def upload(request: Request, file: UploadFile = File(...)):
    check_rate_limit(request, limit=15)
    filename = Path(file.filename or "observation").name
    ext = Path(filename).suffix.lower()
    if ext not in {".csv", ".fits", ".fit", ".fz"}:
        raise HTTPException(400, "Only CSV and FITS files are supported.")

    total_bytes = 0
    tmp_path = None
    try:
        with NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            tmp_path = tmp.name
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        413, f"File exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit."
                    )
                tmp.write(chunk)
        if total_bytes == 0:
            raise HTTPException(400, "Uploaded file is empty.")

        result = await asyncio.to_thread(analyze, filename, {"target": filename, "file_path": tmp_path})
        user = _uid(request)
        aid = await asyncio.to_thread(repo.save_analysis, result["target_name"], result, user)
        await asyncio.to_thread(
            repo.save_observation,
            result["target_name"],
            "File upload",
            ext.lstrip("."),
            "User supplied",
            result.get("provenance", {}),
        )
        await asyncio.to_thread(repo.save_model_run, aid, "cosmos-upload-baseline", "1.1.0", {})
        if user:
            await asyncio.to_thread(repo.log_activity, user, "file_uploaded", filename)
        return result
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    finally:
        if tmp_path:
            Path(tmp_path).unlink(missing_ok=True)


@router.post("/simulate/transit")
async def sim_transit(req: SimulationRequest, request: Request):
    check_rate_limit(request)
    try:
        return analyze_transit(req.values, req.time)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/simulate/radial-velocity")
async def sim_rv(req: SimulationRequest, request: Request):
    check_rate_limit(request)
    try:
        times = req.time if req.time is not None else list(range(len(req.values)))
        return keplerian_rv(times, req.values)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/simulate/direct-imaging")
async def sim_imaging(req: SimulationRequest, request: Request):
    check_rate_limit(request)
    return analyze_imaging(req.values)


@router.post("/simulate/biosignature")
async def sim_bio(req: AtmosphereRequest, request: Request):
    check_rate_limit(request)
    try:
        return analyze_atmosphere(req.composition)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/simulate/gravitational-lensing")
async def sim_lensing(
    request: Request,
    mass_solar: float = 1.0,
    lens_distance_pc: float = 100.0,
    source_distance_pc: float = 1000.0,
):
    check_rate_limit(request)
    try:
        return einstein_angle(mass_solar, lens_distance_pc, source_distance_pc)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/uncertainty")
async def uncertainty(req: SimulationRequest, request: Request):
    check_rate_limit(request)
    try:
        return bootstrap_mean(req.values)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/active-learning/priority")
async def active_learning_priority(prediction: float, model_uncertainty: float, request: Request):
    check_rate_limit(request)
    try:
        return uncertainty_priority(prediction, model_uncertainty)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/planets/all")
async def list_all_planets(limit: int = 500):
    safe_limit = min(max(limit, 1), 1000)
    return await get_all_targets_async(safe_limit)


@router.get("/models")
async def models():
    return {"status": "Success", "data": list_models()}


@router.get("/analytics")
async def analytics(request: Request):
    return {"status": "Success", "data": await asyncio.to_thread(repo.summary, _uid(request))}


@router.post("/pipeline/run")
async def run_pipeline(req: PipelineRequest, request: Request):
    check_rate_limit(request)
    target_name = req.target.strip() or "Custom Candidate"
    method = req.method
    data = req.data or {}

    radius_earth = _num(data.get("radius_earth"))
    mass_earth = _num(data.get("mass_earth"))
    temperature = _num(data.get("equilibrium_temperature_k"))
    orbital_distance = _num(data.get("orbital_distance"))
    r_star = _num(data.get("stellar_radius"))
    r_star = r_star if r_star is not None and r_star > 0 else 1.0
    m_star = _num(data.get("stellar_mass"))
    m_star = m_star if m_star is not None and m_star > 0 else 1.0
    stellar_teff = _num(data.get("stellar_teff"))
    stellar_teff = stellar_teff if stellar_teff is not None and stellar_teff > 0 else 5778.0

    special_outputs: dict = {}

    if method == "Transit":
        depth = _num(data.get("transit_depth"))
        if depth is not None and depth >= 0:
            radius_earth = r_star * 109.2 * math.sqrt(depth / 1e6)
        dur = _num(data.get("transit_duration"))
        if dur is not None:
            special_outputs["transit_duration_hrs"] = dur
        per = _num(data.get("transit_period"))
        if per is not None:
            special_outputs["orbital_period_days"] = per
        if data.get("ttv_flag"):
            special_outputs["ttv_detected"] = True
            special_outputs["multi_planet_inference"] = "High Probability"

    elif method == "Radial Velocity":
        shift = _num(data.get("doppler_shift"))
        if shift is not None and shift >= 0:
            period_days = _num(data.get("orbital_period_days"))
            period_days = period_days if period_days is not None and period_days > 0 else 365.25
            mass_earth = (shift / 0.09) * math.pow(m_star, 2.0 / 3.0) * math.pow(period_days / 365.25, 1.0 / 3.0)
            special_outputs["velocity_amplitude_ms"] = shift

    elif method == "Direct Imaging":
        sep = _num(data.get("angular_separation"))
        if sep is not None:
            special_outputs["angular_separation_mas"] = sep
        if data.get("contrast_ratio") is not None:
            special_outputs["contrast_ratio"] = str(data["contrast_ratio"])

    elif method == "Astrometry":
        wobble_uas = _num(data.get("astrometric_wobble"))
        if wobble_uas is not None and wobble_uas >= 0:
            dist_pc = _num(data.get("distance_pc"))
            dist_pc = dist_pc if dist_pc is not None and dist_pc > 0 else 10.0
            a_au = orbital_distance if orbital_distance is not None and orbital_distance > 0 else 1.0
            wobble_arcsec = wobble_uas / 1e6
            mass_solar = wobble_arcsec * m_star * (dist_pc / a_au)
            mass_earth = mass_solar * 333000.0
            special_outputs["astrometric_signature_uas"] = wobble_uas

    elif method == "Gravitational Microlensing":
        ratio = _num(data.get("mass_ratio"))
        if ratio is not None and ratio >= 0:
            mass_earth = ratio * m_star * 333000.0
            special_outputs["mass_ratio"] = ratio
        crossing = _num(data.get("crossing_time"))
        if crossing is not None:
            special_outputs["einstein_crossing_time_days"] = crossing

    elif method == "Orbital Phase Curve":
        phase_var = _num(data.get("phase_variation"))
        if phase_var is not None:
            special_outputs["phase_variation_ppm"] = phase_var
        special_outputs["albedo_assumed"] = 0.3

    elif method == "Spectroscopic Detection":
        comp = data.get("composition")
        if isinstance(comp, dict) and comp:
            atmo = analyze_atmosphere(comp)
            special_outputs["molecules_detected"] = atmo["molecules_detected"]
            special_outputs["biosignature_indicator"] = atmo["potential_biosignature_evidence"]
        else:
            special_outputs["status"] = "Provide atmospheric composition fractions for spectral assessment"

    # Physical derived properties
    density = None
    if radius_earth is not None and radius_earth > 0 and mass_earth is not None and mass_earth >= 0:
        # Earth-normalized bulk density (rho / rho_earth)
        density = mass_earth / (radius_earth**3)

    albedo = _num(data.get("albedo"))
    albedo = max(0.0, min(0.95, albedo)) if albedo is not None else 0.3
    if orbital_distance is not None and orbital_distance > 0 and temperature is None:
        # Physically accurate equilibrium temperature: T_eq = T_star * (1 - A)^(1/4) * sqrt(R_star_AU / (2 * a_AU))
        r_star_au = r_star * RSUN_IN_AU
        temperature = stellar_teff * ((1.0 - albedo) ** 0.25) * math.sqrt(r_star_au / (2.0 * orbital_distance))

    # Unified Kopparapu HZ calculation
    hz = habitable_zone_bounds(stellar_teff, r_star)
    luminosity_solar = hz["luminosity_solar"]
    stellar_flux = (
        luminosity_solar / (orbital_distance**2)
        if orbital_distance is not None and orbital_distance > 0
        else None
    )

    in_conservative_hz = False
    in_optimistic_hz = False
    if orbital_distance is not None and orbital_distance > 0:
        in_conservative_hz = hz["conservative_inner_au"] <= orbital_distance <= hz["conservative_outer_au"]
        in_optimistic_hz = hz["optimistic_inner_au"] <= orbital_distance <= hz["optimistic_outer_au"]

    is_tidally_locked = (
        orbital_distance < 0.2 * (m_star**0.33)
        if orbital_distance is not None and orbital_distance > 0
        else False
    )

    # Atmospheric Retention (Jeans Escape)
    retains_water = False
    retains_oxygen = False
    if (
        mass_earth is not None
        and mass_earth > 0
        and radius_earth is not None
        and radius_earth > 0
        and temperature is not None
        and temperature > 0
    ):
        v_esc = 11.2 * math.sqrt(mass_earth / radius_earth)

        def _v_th(amu: float) -> float:
            return math.sqrt(3.0 * 1.38e-23 * temperature / (amu * 1.66e-27)) / 1000.0

        retains_water = v_esc > 6.0 * _v_th(18.0)
        retains_oxygen = v_esc > 6.0 * _v_th(32.0)

    retains_atmosphere = retains_water or retains_oxygen
    is_rocky = mass_earth is not None and 0.1 <= mass_earth <= 10.0 and (radius_earth is None or radius_earth <= 2.2)
    surface_liquid_water = in_optimistic_hz and is_rocky and retains_water

    habitability_status = "Unfavorable"
    score = 0.1
    if in_conservative_hz and is_rocky and retains_atmosphere:
        habitability_status = "Potentially Habitable (Conservative)"
        score = 0.95
    elif in_optimistic_hz and is_rocky:
        habitability_status = "Potentially Habitable (Optimistic)"
        score = 0.75
    elif in_optimistic_hz and mass_earth is None and radius_earth is not None and radius_earth <= 2.2:
        habitability_status = "Habitable Zone (Mass Pending)"
        score = 0.65
    elif in_optimistic_hz:
        habitability_status = "Habitable Zone (Non-Rocky)"
        score = 0.40

    # Validation & real anomaly check when requested
    fpp = _num(data.get("fpp"))
    fpp = max(0.0, min(1.0, fpp)) if fpp is not None else 0.01
    anomaly_score = 0.0
    if data.get("anomaly_check"):
        ml_res = await asyncio.to_thread(
            CandidateAnomalyDetector().score,
            {"pl_rade": radius_earth, "pl_orbper": _num(data.get("transit_period")) or _num(data.get("orbital_period_days"))},
        )
        if ml_res.get("status") == "Success":
            anomaly_score = float(max(0.0, min(1.0, 0.5 - ml_res["decision_score"])))
        else:
            anomaly_score = 0.15

    validation = {
        "false_positive_prob": round(fpp, 4),
        "validated": fpp < 0.05,
        "anomaly_score": round(anomaly_score, 4),
        "multi_planet_system": bool(data.get("ttv_flag") or data.get("multi_planet")),
    }

    target_data = {
        "pl_name": target_name,
        "pl_rade": round(radius_earth, 3) if radius_earth is not None else None,
        "pl_masse": round(mass_earth, 3) if mass_earth is not None else None,
        "pl_orbper": _num(data.get("transit_period")) or _num(data.get("orbital_period_days")),
        "pl_eqt": round(temperature, 2) if temperature is not None else None,
        "pl_insol": round(stellar_flux, 3) if stellar_flux is not None else None,
        "st_teff": stellar_teff,
        "st_mass": m_star,
        "st_rad": r_star,
    }
    derived_phys = planet_physics(radius_earth, mass_earth, target_data["pl_orbper"], m_star)

    result = {
        "status": "Success",
        "target": target_name,
        "target_name": target_name,
        "method": method,
        "target_data": target_data,
        "properties": {
            "radius_earth": round(radius_earth, 2) if radius_earth is not None else None,
            "mass_earth": round(mass_earth, 2) if mass_earth is not None else None,
            "density": round(density, 2) if density is not None else None,
            "equilibrium_temperature_k": round(temperature, 2) if temperature is not None else None,
        },
        "physics_cgs": derived_phys,
        "special_outputs": special_outputs,
        "validation": validation,
        "habitability": {
            "status": habitability_status,
            "score": score,
            "stellar_flux_earth": round(stellar_flux, 2) if stellar_flux is not None else None,
            "in_conservative_hz": in_conservative_hz,
            "in_optimistic_hz": in_optimistic_hz,
            "is_tidally_locked": is_tidally_locked,
            "retains_water_atmosphere": retains_water,
            "surface_liquid_water_potential": surface_liquid_water,
        },
        "candidate_assessment": {
            "score": round(score * 100, 1),
            "label": habitability_status,
            "false_positive_risk": round(fpp * 100, 1),
            "uncertainty": round(max(0.05, 1.0 - score) * 0.5, 4),
            "not_confirmation": True,
        },
        "evidence_fusion": {
            "habitability": score,
            "validation_confidence": round(1.0 - fpp, 4),
        },
        "provenance": {
            "pipeline_version": "COSMOS-5.1",
            "method": method,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        },
    }

    user = _uid(request)
    aid = await asyncio.to_thread(repo.save_analysis, target_name, result, user)
    result["analysis_id"] = aid
    await asyncio.to_thread(repo.save_model_run, aid, f"pipeline-{method.lower().replace(' ', '-')}", "5.1.0", {})
    if user:
        await asyncio.to_thread(repo.log_activity, user, "pipeline_run", f"{target_name} ({method})")
    return result


@router.get("/analysis/{aid}/csv")
async def report_csv(aid: str, request: Request):
    rec = await asyncio.to_thread(repo.get_analysis_record, aid)
    if not rec:
        raise HTTPException(404, "Analysis not found")
    _assert_analysis_access(rec, request)
    data = await asyncio.to_thread(repo.analysis_csv, aid)
    return Response(
        data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=cosmos-{aid}.csv"},
    )


@router.get("/analysis/{aid}/pdf")
async def report_pdf(aid: str, request: Request):
    rec = await asyncio.to_thread(repo.get_analysis_record, aid)
    if not rec:
        raise HTTPException(404, "Analysis not found")
    _assert_analysis_access(rec, request)
    try:
        pdf_bytes = await asyncio.to_thread(render_pdf, rec["result"])
    except ImportError:
        raise HTTPException(503, "PDF export requires reportlab to be installed on the server.")
    return Response(
        pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=cosmos-{aid}.pdf"},
    )


@router.get("/analysis/{aid}/public")
async def public_report(aid: str, request: Request):
    rec = await asyncio.to_thread(repo.get_analysis_record, aid)
    if not rec:
        raise HTTPException(404, "Analysis not found")
    _assert_analysis_access(rec, request)
    public_token = rec.get("public_token") or rec["result"].get("provenance", {}).get("public_token")
    return {
        "status": "Success",
        "public_token": public_token,
        "public_url": f"/api/public/analysis/{public_token}",
        "data": rec["result"],
    }


@router.get("/public/analysis/{token}")
async def public_analysis_route(token: str):
    result = await asyncio.to_thread(repo.public_analysis, token)
    if not result:
        raise HTTPException(404, "Public analysis not found")
    return {"status": "Success", "data": result, "read_only": True}


@router.get("/analysis/target/{target_name:path}/trend")
async def trend(target_name: str, request: Request):
    u = current_user(request)
    scoped_uid = None if (u and u.get("role") == "admin") else (u.get("sub") if u else None)
    return {"status": "Success", "data": await asyncio.to_thread(repo.analysis_trend, target_name, scoped_uid)}


@router.post("/analysis/batch")
async def batch(req: CompareRequest, request: Request):
    check_rate_limit(request, limit=15)
    user = _uid(request)
    out = []
    for name in req.targets:
        try:
            r = await asyncio.to_thread(analyze, name, {"target": name})
            await asyncio.to_thread(repo.save_analysis, name, r, user)
            out.append({"target": name, "result": r})
        except Exception as exc:
            out.append({"target": name, "status": "Failed", "message": str(exc)})
    return {"status": "Success", "data": out}


@router.get("/solar-system/position/{planet_name}")
async def solar_position(planet_name: str):
    # Visualization-grade circular heliocentric phase approximation (UTC epoch J2000).
    periods = {
        "Mercury": 87.97,
        "Venus": 224.7,
        "Earth": 365.25,
        "Mars": 687.0,
        "Jupiter": 4332.6,
        "Saturn": 10759.0,
        "Uranus": 30687.0,
        "Neptune": 60190.0,
    }
    name = next((k for k in periods if k.lower() == planet_name.lower()), None)
    if not name:
        raise HTTPException(404, "Solar System planet not found")
    now = datetime.now(timezone.utc)
    days = (now - datetime(2000, 1, 1, tzinfo=timezone.utc)).total_seconds() / 86400.0
    phase = (days / periods[name]) * 2.0 * math.pi
    return {
        "status": "Success",
        "planet": name,
        "timestamp_utc": now.isoformat(),
        "normalized_heliocentric_position": {"x": math.cos(phase), "z": math.sin(phase)},
        "data_status": "Visualization ephemeris approximation",
        "note": "Use a validated ephemeris kernel/service for precision astrometry.",
    }


@router.get("/solar-system/planets")
async def solar_planets():
    rows = [
        ("Mercury", 0.055, 0.383, 87.97, 167),
        ("Venus", 0.815, 0.949, 224.7, 464),
        ("Earth", 1.0, 1.0, 365.25, 288),
        ("Mars", 0.107, 0.532, 687.0, 210),
        ("Jupiter", 317.8, 11.21, 4332.6, 165),
        ("Saturn", 95.2, 9.45, 10759.0, 134),
        ("Uranus", 14.5, 4.01, 30687.0, 76),
        ("Neptune", 17.1, 3.88, 60190.0, 72),
    ]
    return {
        "status": "Success",
        "data": [
            {
                "name": n,
                "mass_earth": m,
                "radius_earth": r,
                "orbital_period_days": p,
                "temperature_k": t,
                "physics": planet_physics(r, m, p, 1.0),
            }
            for n, m, r, p, t in rows
        ],
    }


@router.get("/planets")
async def planets(query: Optional[str] = None, limit: int = 20, offset: int = 0):
    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)
    return {
        "status": "Success",
        "data": await asyncio.to_thread(repo.list_planets, query, limit, offset),
        "total": await asyncio.to_thread(repo.count_planets, query),
        "limit": limit,
        "offset": offset,
    }


@router.post("/planets")
async def create_planet(data: dict, request: Request):
    require_role(request, "researcher", "admin")
    try:
        p = await asyncio.to_thread(repo.upsert_planet, data, "COSMOS user")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"status": "Success", "id": p.id, "name": p.name}


@router.put("/planets/{planet_id}")
async def update_planet(planet_id: int, data: dict, request: Request):
    require_role(request, "admin", "researcher")
    p = await asyncio.to_thread(repo.update_planet_by_id, planet_id, data, "COSMOS user")
    if not p:
        raise HTTPException(404, "Planet not found")
    return {"status": "Success", "id": p.id, "name": p.name}


@router.delete("/planets/{planet_id}")
async def delete_planet(planet_id: int, request: Request):
    u = require_role(request, "admin")
    with SessionLocal() as db:
        p = db.get(Planet, planet_id)
        if not p:
            raise HTTPException(404, "Planet not found")
        name = p.name
        db.delete(p)
        db.commit()
    await asyncio.to_thread(repo.log_activity, u["sub"], "planet_deleted", name)
    return {"status": "Success"}


@router.post("/compare")
async def compare(req: CompareRequest, request: Request):
    check_rate_limit(request)
    results = await asyncio.gather(*(search_target_async(name) for name in req.targets))
    rows = []
    for name, r in zip(req.targets, results):
        if r.get("status") == "Success":
            d = r["data"]
            rows.append(
                {
                    "name": d.get("pl_name", name),
                    "radius_earth": d.get("pl_rade"),
                    "mass_earth": d.get("pl_masse"),
                    "period_days": d.get("pl_orbper"),
                    "temperature_k": d.get("pl_eqt"),
                    "stellar_flux": d.get("pl_insol"),
                    "source": r.get("source"),
                }
            )
        else:
            rows.append({"name": name, "status": r.get("status"), "message": r.get("message")})
    return {"status": "Success", "data": rows}


@router.post("/users/{user_id}/saved-targets")
async def add_saved(user_id: str, req: SaveTargetRequest, request: Request):
    u = require_user(request)
    if u["sub"] != user_id:
        raise HTTPException(403, "Cannot modify another user")
    return {
        "status": "Success",
        "id": await asyncio.to_thread(repo.save_target, user_id, req.target_name, req.planet_id),
    }


@router.get("/users/{user_id}/saved-targets")
async def get_saved(user_id: str, request: Request, limit: int = 50, offset: int = 0):
    u = require_user(request)
    if u["sub"] != user_id:
        raise HTTPException(403, "Forbidden")
    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)
    return {"status": "Success", "data": await asyncio.to_thread(repo.saved_targets, user_id, limit, offset)}


@router.delete("/users/{user_id}/saved-targets/{saved_id}")
async def remove_saved(user_id: str, saved_id: int, request: Request):
    u = require_user(request)
    if u["sub"] != user_id:
        raise HTTPException(403, "Forbidden")
    ok = await asyncio.to_thread(repo.delete_saved_target, user_id, saved_id)
    if not ok:
        raise HTTPException(404, "Saved target not found")
    return {"status": "Success"}


@router.get("/users/{user_id}/activity")
async def activity(user_id: str, request: Request):
    u = require_user(request)
    if u["sub"] != user_id and u["role"] != "admin":
        raise HTTPException(403, "Forbidden")
    return {"status": "Success", "data": await asyncio.to_thread(repo.user_activity, user_id)}


@router.post("/comments")
async def create_comment(req: CommentRequest, request: Request):
    u = require_user(request)
    return {
        "status": "Success",
        "data": await asyncio.to_thread(repo.add_comment, u["sub"], req.target_name, req.body),
    }


@router.get("/comments/{target_name:path}")
async def get_comments(target_name: str):
    return {"status": "Success", "data": await asyncio.to_thread(repo.comments, target_name)}


@router.post("/alerts")
async def add_alert(req: AlertRequest, request: Request):
    u = require_user(request)
    return {
        "status": "Success",
        "id": await asyncio.to_thread(repo.create_alert, u["sub"], req.target_name, req.alert_type),
    }


@router.get("/users/{user_id}/alerts")
async def alerts(user_id: str, request: Request):
    u = require_user(request)
    if u["sub"] != user_id:
        raise HTTPException(403, "Forbidden")
    return {"status": "Success", "data": await asyncio.to_thread(repo.user_alerts, user_id)}


@router.get("/active-learning/queue")
async def al_queue(request: Request):
    require_role(request, "researcher", "admin")
    return {"status": "Success", "data": await asyncio.to_thread(repo.active_learning_queue)}
