import asyncio
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.core.limits import check_rate_limit
from app.core.security import require_role
from app.db import repository as repo
from app.science.habitability import habitable_zone_bounds
from app.science.transit_sim import simulate_transit_curve
from app.services import space_apis as space

space_router = APIRouter(prefix="/api/space", tags=["Space APIs"])


class TransitSimRequest(BaseModel):
    rp_rs: float = Field(default=0.1, ge=0.005, le=0.35)
    impact_param: float = Field(default=0.2, ge=0.0, le=1.1)
    u1: float = Field(default=0.3, ge=0.0, le=1.0)
    u2: float = Field(default=0.2, ge=-0.5, le=1.0)
    planet_position_pct: float = Field(default=50.0, ge=0.0, le=100.0)
    num_points: int = Field(default=81, ge=21, le=201)


class HZCalcRequest(BaseModel):
    stellar_teff_k: float = Field(default=5778.0, ge=2600.0, le=7200.0)
    stellar_radius_solar: float = Field(default=1.0, ge=0.05, le=20.0)
    stellar_luminosity_solar: Optional[float] = Field(default=None, gt=0.0)


@space_router.get("/apod")
async def get_apod(request: Request):
    check_rate_limit(request)
    return await space.fetch_apod()


@space_router.get("/images")
async def get_images(request: Request, q: str = "exoplanet", limit: int = 12):
    check_rate_limit(request)
    return await space.fetch_nasa_images(q, limit)


@space_router.get("/exoplanets/rocky")
async def get_rocky(request: Request, limit: int = 50):
    check_rate_limit(request)
    return await space.fetch_rocky_exoplanets(limit)


@space_router.get("/exoplanets/recent")
async def get_recent(request: Request, limit: int = 25):
    check_rate_limit(request)
    return await space.fetch_recent_exoplanets(limit)


@space_router.post("/catalog/sync")
async def sync_catalog(request: Request, limit: int = 300):
    require_role(request, "researcher", "admin")
    check_rate_limit(request, limit=10)
    try:
        return await space.sync_pscomppars_to_db(limit)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"NASA TAP sync failed: {exc}")


@space_router.get("/tess")
async def get_tess(
    request: Request,
    disposition: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
):
    check_rate_limit(request)
    safe_limit = min(max(limit, 1), 100)
    safe_offset = max(offset, 0)
    items = await asyncio.to_thread(repo.list_tess_candidates, disposition, safe_limit, safe_offset)
    total = await asyncio.to_thread(repo.count_tess_candidates, disposition)
    return {
        "status": "Success",
        "source": "Local DB (synced from NASA TESS TOI)",
        "data": items,
        "total": total,
        "limit": safe_limit,
        "offset": safe_offset,
    }


@space_router.post("/tess/sync")
async def sync_tess(request: Request, limit: int = 200):
    require_role(request, "researcher", "admin")
    check_rate_limit(request, limit=10)
    try:
        return await space.sync_tess_candidates(limit)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TESS TOI sync failed: {exc}")


@space_router.get("/habitable-catalog")
async def get_habitable_catalog(request: Request, limit: int = 30):
    check_rate_limit(request)
    safe_limit = min(max(limit, 1), 100)
    live = await space.fetch_rocky_exoplanets(limit=max(safe_limit, 50))
    if live.get("status") == "Success" and live.get("data"):
        return {
            "status": "Success",
            "source": live.get("source"),
            "disclaimer": "ESI and Kopparapu HZ classifications are scientific estimates, not evidence of life.",
            "data": live["data"][:safe_limit],
        }
    local = await asyncio.to_thread(repo.top_habitable_local, safe_limit)
    return {
        "status": "Success",
        "source": "Local COSMOS catalog (offline fallback)",
        "disclaimer": "ESI and Kopparapu HZ classifications are scientific estimates, not evidence of life.",
        "data": local,
    }


@space_router.get("/neo")
async def get_neo(request: Request, limit: int = 15):
    check_rate_limit(request)
    return await space.fetch_neo_close_approaches(limit)


@space_router.get("/fireballs")
async def get_fireballs(request: Request, limit: int = 15):
    check_rate_limit(request)
    return await space.fetch_fireballs(limit)


@space_router.get("/eonet")
async def get_eonet(request: Request, limit: int = 10):
    check_rate_limit(request)
    return await space.fetch_eonet_events(limit)


@space_router.get("/iss")
async def get_iss(request: Request):
    check_rate_limit(request)
    return await space.fetch_iss_position()


@space_router.get("/horizons/{planet_name}")
async def get_horizons(planet_name: str, request: Request):
    check_rate_limit(request)
    res = await space.fetch_horizons_ephemeris(planet_name)
    if res.get("status") == "NotFound":
        raise HTTPException(status_code=404, detail=res.get("message", "Unknown body"))
    return res


@space_router.get("/simbad/{target_name:path}")
async def get_simbad(target_name: str, request: Request):
    check_rate_limit(request)
    return await space.fetch_simbad_object(target_name)


@space_router.post("/transit-simulate")
async def transit_simulate(req: TransitSimRequest):
    return simulate_transit_curve(
        rp_rs=req.rp_rs,
        impact_param=req.impact_param,
        u1=req.u1,
        u2=req.u2,
        planet_position_pct=req.planet_position_pct,
        num_points=req.num_points,
    )


@space_router.post("/hz-calculator")
async def hz_calculator(req: HZCalcRequest):
    return habitable_zone_bounds(
        stellar_teff=req.stellar_teff_k,
        stellar_radius=req.stellar_radius_solar,
        stellar_luminosity=req.stellar_luminosity_solar,
    )
