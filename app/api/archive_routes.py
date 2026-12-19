import asyncio
from typing import Optional

from fastapi import APIRouter, HTTPException, Request

from app.core.limits import check_rate_limit
from app.services import exoplanet_archive as nea

archive_router = APIRouter(prefix="/api/archive", tags=["NASA Exoplanet Archive"])


@archive_router.get("/stats")
async def archive_stats(request: Request):
    check_rate_limit(request)
    return await nea.fetch_archive_stats()


@archive_router.get("/kepler")
async def archive_kepler(
    request: Request,
    disposition: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
):
    check_rate_limit(request)
    return await nea.fetch_koi_cumulative(disposition=disposition, query=query, limit=limit, offset=offset)


@archive_router.get("/stellar-hosts")
async def archive_stellar_hosts(
    request: Request,
    query: Optional[str] = None,
    min_planets: int = 1,
    limit: int = 50,
    offset: int = 0,
):
    check_rate_limit(request)
    return await nea.fetch_stellar_hosts(query=query, min_planets=min_planets, limit=limit, offset=offset)


@archive_router.get("/planet/{pl_name:path}/publications")
async def archive_planet_publications(pl_name: str, request: Request):
    check_rate_limit(request)
    return await nea.fetch_planet_publications(pl_name)


@archive_router.get("/ephemeris/{pl_name:path}")
async def archive_ephemeris(pl_name: str, request: Request, count: int = 5):
    check_rate_limit(request)
    res = await nea.predict_transit_ephemeris(pl_name, count=count)
    if res.get("status") == "NotFound":
        raise HTTPException(status_code=404, detail=res.get("message", "No ephemeris found"))
    return res


@archive_router.get("/spectra/{pl_name:path}")
async def archive_spectra(pl_name: str, request: Request):
    check_rate_limit(request)
    return await nea.fetch_transmission_spectra(pl_name)


@archive_router.get("/reference/{method}")
async def archive_reference(method: str, request: Request, limit: int = 100):
    check_rate_limit(request)
    res = await asyncio.to_thread(nea.load_local_reference_method, method, min(max(limit, 1), 250))
    if res.get("status") == "InvalidMethod":
        raise HTTPException(status_code=400, detail=res.get("message"))
    return res


@archive_router.get("/query")
async def archive_query(request: Request, table: str = "pscomppars", query: Optional[str] = None, limit: int = 30):
    check_rate_limit(request)
    try:
        return await nea.query_archive_table(table=table, query=query, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
