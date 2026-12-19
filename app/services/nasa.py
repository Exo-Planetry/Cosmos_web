import asyncio
import json
import httpx
from app.core.cache import cache_set, get as cache_get

FIELDS = [
    "pl_name",
    "hostname",
    "disc_year",
    "discoverymethod",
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
    "sy_dist",
    "disc_facility",
    "pl_bmassprov",
    "pl_dens",
    "pl_ratdor",
]

CURATED = [
    {"pl_name": "Kepler-22 b", "pl_orbper": 289.86, "pl_rade": 2.38, "pl_eqt": 262.0, "pl_insol": 1.11},
    {"pl_name": "TOI-700 d", "pl_orbper": 37.42, "pl_rade": 1.14, "pl_eqt": 269.0, "pl_insol": 0.85},
    {"pl_name": "TRAPPIST-1 e", "pl_orbper": 6.10, "pl_rade": 0.92, "pl_eqt": 251.0, "pl_insol": 0.66},
    {"pl_name": "K2-18 b", "pl_orbper": 32.94, "pl_rade": 2.61, "pl_eqt": 265.0, "pl_insol": 1.0},
    {"pl_name": "Kepler-186 f", "pl_orbper": 129.94, "pl_rade": 1.17, "pl_eqt": 188.0, "pl_insol": 0.32},
]


def _escape_adql_like(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("'", "''")
        .replace("%", "")
        .replace("_", " ")
        .strip()
    )


async def _get(url: str, params=None, timeout: int = 15):
    async with httpx.AsyncClient(timeout=timeout, headers={"User-Agent": "COSMOS/5.1"}) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        return r.json()


def _norm(rows):
    text_fields = {"pl_name", "hostname", "discoverymethod", "disc_facility", "pl_bmassprov"}
    for row in rows:
        for k, v in list(row.items()):
            if k not in text_fields and v not in (None, ""):
                try:
                    row[k] = float(v)
                except (TypeError, ValueError):
                    pass
    return rows


async def search_target_async(name: str):
    q = (name or "").strip()
    if not q:
        return {"status": "NotFound", "source": "NASA Exoplanet Archive", "message": "Target name is required"}
    key = "nasa:" + q.lower()
    cached = cache_get(key)
    if cached:
        return cached
    safe_q = _escape_adql_like(q)
    if not safe_q:
        return {"status": "NotFound", "source": "NASA Exoplanet Archive", "message": "Invalid target name"}
    sql = f"select {','.join(FIELDS)} from ps where pl_name like '%{safe_q}%' and default_flag=1"
    try:
        rows = _norm(await _get("https://exoplanetarchive.ipac.caltech.edu/TAP/sync", {"query": sql, "format": "json"}))
        if not rows:
            return {"status": "NotFound", "source": "NASA Exoplanet Archive", "message": "No catalog record found"}
        data = rows[0]
        result = {
            "status": "Success",
            "source": "NASA Exoplanet Archive TAP",
            "data": data,
            "data_status": "Catalogued",
            "missing_fields": [k for k in FIELDS if data.get(k) is None],
        }
        return cache_set(key, result)
    except Exception as exc:
        return {"status": "Unavailable", "source": "NASA Exoplanet Archive", "message": str(exc)}


def search_target(name: str):
    return asyncio.run(search_target_async(name))


async def mast_search_async(target: str):
    payload = {
        "service": "Mast.Caom.Filtered",
        "params": {
            "columns": "*",
            "filters": [{"paramName": "target_name", "values": [target]}],
        },
        "format": "json",
        "pagesize": 50,
    }
    try:
        result = await _get(
            "https://mast.stsci.edu/api/v0/invoke",
            params={"request": json.dumps(payload)},
            timeout=15,
        )
        return {
            "status": "Success",
            "source": "MAST CAOM",
            "data": result.get("data", []),
            "data_status": "Archive metadata",
        }
    except Exception as exc:
        return {"status": "Unavailable", "source": "MAST CAOM", "message": str(exc)}


def mast_search(target: str):
    return asyncio.run(mast_search_async(target))


def known_targets():
    return CURATED


async def get_all_targets_async(limit: int = 500):
    safe_limit = min(max(int(limit), 1), 1000)
    key = f"nasa:all:{safe_limit}"
    cached = cache_get(key)
    if cached:
        return cached
    sql = f"select TOP {safe_limit} {','.join(FIELDS)} from ps where default_flag=1 order by disc_year desc"
    try:
        rows = _norm(await _get("https://exoplanetarchive.ipac.caltech.edu/TAP/sync", {"query": sql, "format": "json"}))
        if not rows:
            return {"status": "Error", "message": "No records found"}
        result = {"status": "Success", "source": "NASA Exoplanet Archive", "data": rows}
        return cache_set(key, result)
    except Exception as exc:
        return {"status": "Unavailable", "message": str(exc)}


def get_all_targets(limit: int = 500):
    return asyncio.run(get_all_targets_async(limit))
