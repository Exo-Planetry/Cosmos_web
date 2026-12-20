"""Free, no-API-key public space, cosmos, and exoplanet API clients with persistent DB caching."""

import asyncio
import json
import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx
from sqlalchemy import select

from app.db.database import SessionLocal
from app.db.models import ExternalCache, Planet, TessCandidate
from app.science.habitability import classify_hz, compute_esi

logger = logging.getLogger(__name__)
USER_AGENT = "COSMOS-Explorer/5.1 (research-platform)"

HORIZONS_IDS = {
    "mercury": "199",
    "venus": "299",
    "earth": "399",
    "mars": "499",
    "jupiter": "599",
    "saturn": "699",
    "uranus": "799",
    "neptune": "899",
    "pluto": "999",
}


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _num(v: Any) -> Optional[float]:
    if v in (None, "") or isinstance(v, bool):
        return None
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def _cache_get(key: str) -> Optional[dict]:
    now = _now_utc()
    with SessionLocal() as db:
        row = db.get(ExternalCache, key)
        if not row:
            return None
        exp = row.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now:
            return None
        try:
            return json.loads(row.payload_json)
        except json.JSONDecodeError:
            return None


def _cache_get_stale(key: str) -> Optional[dict]:
    with SessionLocal() as db:
        row = db.get(ExternalCache, key)
        if not row:
            return None
        try:
            return json.loads(row.payload_json)
        except json.JSONDecodeError:
            return None


def _cache_set(key: str, source: str, payload: dict, ttl_seconds: int = 3600) -> dict:
    now = _now_utc()
    expires = now + timedelta(seconds=ttl_seconds)
    with SessionLocal() as db:
        db.merge(
            ExternalCache(
                cache_key=key,
                source=source,
                payload_json=json.dumps(payload, default=str),
                fetched_at=now,
                expires_at=expires,
            )
        )
        db.commit()
    return payload


async def _fetch_json(url: str, params: Optional[dict] = None, timeout: int = 20) -> Any:
    async with httpx.AsyncClient(
        timeout=timeout,
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
    ) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        return r.json()


def _enrich_exoplanet_row(row: dict) -> dict:
    r = _num(row.get("pl_rade"))
    m = _num(row.get("pl_bmasse"))
    if m is None:
        m = _num(row.get("pl_masse"))
    s = _num(row.get("pl_insol"))
    t = _num(row.get("pl_eqt"))
    teff = _num(row.get("st_teff")) or 5778.0
    esi = compute_esi(r, s, t, m)
    hz = classify_hz(s, t, teff)
    enriched = dict(row)
    enriched["pl_masse"] = m
    enriched["esi_score"] = esi
    enriched["hz_class"] = hz
    return enriched


# ---------------------------------------------------------------------------
# 1. NASA Astronomy Picture of the Day (No API key!)
# ---------------------------------------------------------------------------
async def fetch_apod() -> dict:
    import html as _html
    import re as _re

    def _strip_html(raw: Any) -> str:
        text = _html.unescape(str(raw or ""))
        text = _re.sub(r"<[^>]+>", " ", text)
        return _re.sub(r"\s+", " ", text).strip()

    key = "nasa:apod"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached and cached.get("url") and "/image-article/" not in str(cached.get("url")):
        return cached
    try:
        data = await _fetch_json("https://science.nasa.gov/wp-json/wp/v2/apod-basic", timeout=12)
        item = data[0] if isinstance(data, list) and data else data
        raw_url = str(item.get("url") or "").strip()
        raw_hdurl = str(item.get("hdurl") or "").strip()
        raw_img = str(item.get("image_url") or "").strip()
        is_image_url = lambda u: bool(u) and any(
            u.lower().split("?")[0].endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif")
        )
        image_url = (
            raw_hdurl if is_image_url(raw_hdurl)
            else raw_url if is_image_url(raw_url)
            else raw_img if is_image_url(raw_img)
            else raw_hdurl or raw_img or ""
        )
        if not image_url and "/image-article/" not in raw_url:
            image_url = raw_url
        explanation = _strip_html(item.get("explanation") or item.get("excerpt") or "")
        explanation = _re.sub(r"^Explanation:\s*", "", explanation, flags=_re.IGNORECASE).strip()
        result = {
            "status": "Success",
            "source": "NASA APOD",
            "title": _strip_html(item.get("title") or item.get("headline") or "Astronomy Picture of the Day"),
            "date": item.get("date") or _now_utc().date().isoformat(),
            "explanation": explanation,
            "url": image_url,
            "hdurl": raw_hdurl or image_url,
            "page_url": item.get("permalink") or (raw_url if "/image-article/" in raw_url else ""),
            "media_type": item.get("media_type") or "image",
            "copyright": _strip_html(item.get("copyright") or item.get("credit") or "NASA") or "NASA",
        }
        return await asyncio.to_thread(_cache_set, key, "NASA APOD", result, 21600)
    except Exception as exc:
        logger.warning("NASA APOD fetch failed: %s", exc)
        stale = await asyncio.to_thread(_cache_get_stale, key)
        if stale:
            return stale
        # Try NASA Image Library fallback so UI still shows real NASA imagery
        imgs = await fetch_nasa_images("james webb nebula galaxy", limit=1)
        first = (imgs.get("items") or [{}])[0]
        return {
            "status": "Fallback",
            "source": "NASA Image Library (APOD fallback)",
            "title": first.get("title") or "Deep Space Observation",
            "date": _now_utc().date().isoformat(),
            "explanation": first.get("description") or "Featured cosmic observation from the NASA Image Archive.",
            "url": first.get("thumb_url") or "",
            "hdurl": first.get("thumb_url") or "",
            "media_type": "image",
            "copyright": first.get("center") or "NASA",
        }


# ---------------------------------------------------------------------------
# 2. NASA Image & Video Library (No API key!)
# ---------------------------------------------------------------------------
async def fetch_nasa_images(query: str = "exoplanet", limit: int = 12) -> dict:
    q = (query or "exoplanet").strip()[:100]
    safe_limit = min(max(int(limit), 1), 30)
    key = f"nasa:images:{q.lower()}:{safe_limit}"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached
    try:
        raw = await _fetch_json(
            "https://images-api.nasa.gov/search",
            params={"q": q, "media_type": "image", "page_size": safe_limit},
            timeout=15,
        )
        items = []
        for entry in (raw.get("collection", {}).get("items") or [])[:safe_limit]:
            meta = (entry.get("data") or [{}])[0]
            links = entry.get("links") or []
            thumb = next((l.get("href") for l in links if l.get("href")), "")
            if not thumb:
                continue
            items.append(
                {
                    "nasa_id": meta.get("nasa_id", ""),
                    "title": meta.get("title", "Untitled"),
                    "description": (meta.get("description") or "")[:360],
                    "date_created": (meta.get("date_created") or "")[:10],
                    "center": meta.get("center") or "NASA",
                    "thumb_url": thumb,
                }
            )
        result = {"status": "Success", "source": "NASA Image Library", "query": q, "items": items}
        return await asyncio.to_thread(_cache_set, key, "NASA Image Library", result, 43200)
    except Exception as exc:
        logger.warning("NASA Image Library failed for '%s': %s", q, exc)
        stale = await asyncio.to_thread(_cache_get_stale, key)
        if stale:
            return stale
        return {"status": "Unavailable", "source": "NASA Image Library", "query": q, "items": [], "message": str(exc)}


# ---------------------------------------------------------------------------
# 3. NASA Exoplanet Archive TAP (pscomppars) — Confirmed / Rocky / Recent
# ---------------------------------------------------------------------------
async def fetch_rocky_exoplanets(limit: int = 50) -> dict:
    safe_limit = min(max(int(limit), 1), 200)
    key = f"nasa:rocky:{safe_limit}"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached
    sql = (
        f"select top {safe_limit} pl_name,hostname,pl_rade,pl_bmasse,pl_eqt,pl_insol,"
        "pl_orbper,sy_dist,st_teff,st_rad,disc_year,discoverymethod "
        "from pscomppars where pl_rade between 0.5 and 1.6 and pl_insol is not null "
        "order by disc_year desc"
    )
    try:
        rows = await _fetch_json(
            "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
            params={"query": sql, "format": "json"},
            timeout=25,
        )
        enriched = [_enrich_exoplanet_row(r) for r in rows]
        enriched.sort(key=lambda r: r.get("esi_score") or 0.0, reverse=True)
        result = {
            "status": "Success",
            "source": "NASA Exoplanet Archive (pscomppars)",
            "data": enriched,
        }
        return await asyncio.to_thread(_cache_set, key, "NASA TAP pscomppars", result, 21600)
    except Exception as exc:
        logger.warning("NASA rocky query failed: %s", exc)
        stale = await asyncio.to_thread(_cache_get_stale, key)
        if stale:
            return stale
        return {"status": "Unavailable", "source": "NASA Exoplanet Archive", "data": [], "message": str(exc)}


async def fetch_recent_exoplanets(limit: int = 25) -> dict:
    safe_limit = min(max(int(limit), 1), 100)
    key = f"nasa:recent:{safe_limit}"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached
    sql = (
        f"select top {safe_limit} pl_name,hostname,disc_year,discoverymethod,"
        "pl_rade,pl_bmasse,pl_eqt,pl_insol,pl_orbper,sy_dist,st_teff "
        "from pscomppars where disc_year is not null order by disc_year desc"
    )
    try:
        rows = await _fetch_json(
            "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
            params={"query": sql, "format": "json"},
            timeout=25,
        )
        enriched = [_enrich_exoplanet_row(r) for r in rows]
        result = {"status": "Success", "source": "NASA Exoplanet Archive (pscomppars)", "data": enriched}
        return await asyncio.to_thread(_cache_set, key, "NASA TAP pscomppars", result, 21600)
    except Exception as exc:
        logger.warning("NASA recent query failed: %s", exc)
        stale = await asyncio.to_thread(_cache_get_stale, key)
        if stale:
            return stale
        return {"status": "Unavailable", "source": "NASA Exoplanet Archive", "data": [], "message": str(exc)}


async def sync_pscomppars_to_db(limit: int = 300) -> dict:
    """Pull confirmed exoplanets from pscomppars and upsert rich fields into local planets DB."""
    safe_limit = min(max(int(limit), 10), 1000)
    sql = (
        f"select top {safe_limit} pl_name,hostname,pl_rade,pl_bmasse,pl_orbper,pl_eqt,"
        "pl_insol,st_teff,st_mass,st_rad,sy_dist,disc_year,discoverymethod "
        "from pscomppars where pl_rade is not null and pl_eqt is not null "
        "order by disc_year desc"
    )
    rows = await _fetch_json(
        "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
        params={"query": sql, "format": "json"},
        timeout=45,
    )

    def _save(items: list[dict]) -> int:
        saved = 0
        with SessionLocal() as db:
            for row in items:
                name = str(row.get("pl_name") or "").strip()
                if not name:
                    continue
                p = db.scalar(select(Planet).where(Planet.name == name)) or Planet(name=name)
                enriched = _enrich_exoplanet_row(row)
                p.host_star = row.get("hostname") or p.host_star
                p.radius_earth = _num(row.get("pl_rade"))
                p.mass_earth = _num(row.get("pl_bmasse"))
                p.orbital_period_days = _num(row.get("pl_orbper"))
                p.equilibrium_temp_k = _num(row.get("pl_eqt"))
                p.stellar_flux = _num(row.get("pl_insol"))
                p.source = "NASA pscomppars"
                p.payload_json = json.dumps(enriched, default=str)
                db.add(p)
                saved += 1
            db.commit()
        return saved

    count = await asyncio.to_thread(_save, rows)
    return {"status": "Success", "synced": count, "source": "NASA Exoplanet Archive (pscomppars)"}


# ---------------------------------------------------------------------------
# 4. NASA TESS Objects of Interest (TOI) — Live Sync + DB persistence
# ---------------------------------------------------------------------------
async def sync_tess_candidates(limit: int = 200) -> dict:
    safe_limit = min(max(int(limit), 10), 500)
    sql = (
        f"select top {safe_limit} toi,tid,tfopwg_disp,pl_orbper,pl_rade,"
        "pl_eqt,pl_insol,pl_trandep,st_teff,st_rad,st_dist,rastr,decstr "
        "from toi where pl_rade is not null order by toi desc"
    )
    rows = await _fetch_json(
        "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
        params={"query": sql, "format": "json"},
        timeout=35,
    )

    def _save(items: list[dict]) -> int:
        saved = 0
        now = _now_utc()
        with SessionLocal() as db:
            for row in items:
                toi_val = str(row.get("toi") or "").strip()
                if not toi_val:
                    continue
                rade = _num(row.get("pl_rade"))
                eqt = _num(row.get("pl_eqt"))
                insol = _num(row.get("pl_insol"))
                teff = _num(row.get("st_teff")) or 5778.0
                esi = compute_esi(rade, insol, eqt, None)
                hz = classify_hz(insol, eqt, teff)

                rec = db.scalar(select(TessCandidate).where(TessCandidate.toi == toi_val))
                if not rec:
                    rec = TessCandidate(toi=toi_val)
                rec.tid = str(row.get("tid")) if row.get("tid") is not None else None
                rec.pl_name = f"TOI-{toi_val}"
                rec.disposition = row.get("tfopwg_disp") or "PC"
                rec.orbital_period_days = _num(row.get("pl_orbper"))
                rec.radius_earth = rade
                rec.equilibrium_temp_k = eqt
                rec.stellar_flux = insol
                rec.transit_depth_ppm = _num(row.get("pl_trandep"))
                rec.stellar_teff_k = _num(row.get("st_teff"))
                rec.esi_score = esi
                rec.hz_class = hz
                rec.payload_json = json.dumps(row, default=str)
                rec.fetched_at = now
                db.add(rec)
                saved += 1
            db.commit()
        return saved

    count = await asyncio.to_thread(_save, rows)
    return {"status": "Success", "synced": count, "source": "NASA TESS TOI Table"}


# ---------------------------------------------------------------------------
# 5. JPL Near-Earth Object Close Approach (CAD) API (No API key!)
# ---------------------------------------------------------------------------
async def fetch_neo_close_approaches(limit: int = 15) -> dict:
    safe_limit = min(max(int(limit), 1), 50)
    key = f"jpl:cad:{safe_limit}"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached
    today = _now_utc().date().isoformat()
    try:
        raw = await _fetch_json(
            "https://ssd-api.jpl.nasa.gov/cad.api",
            params={"date-min": today, "dist-max": "0.05", "sort": "date", "limit": safe_limit},
            timeout=15,
        )
        fields = raw.get("fields") or []
        items = []
        for row in raw.get("data") or []:
            d = dict(zip(fields, row))
            items.append(
                {
                    "designation": d.get("des"),
                    "close_approach_date": d.get("cd"),
                    "distance_au": _num(d.get("dist")),
                    "velocity_km_s": _num(d.get("v_rel")),
                    "abs_magnitude_h": _num(d.get("h")),
                }
            )
        result = {"status": "Success", "source": "NASA JPL CAD", "count": len(items), "items": items}
        return await asyncio.to_thread(_cache_set, key, "NASA JPL CAD", result, 21600)
    except Exception as exc:
        logger.warning("JPL CAD failed: %s", exc)
        stale = await asyncio.to_thread(_cache_get_stale, key)
        if stale:
            return stale
        return {"status": "Unavailable", "source": "NASA JPL CAD", "items": [], "message": str(exc)}


# ---------------------------------------------------------------------------
# 6. NASA JPL Fireball API (No API key!)
# ---------------------------------------------------------------------------
async def fetch_fireballs(limit: int = 15) -> dict:
    safe_limit = min(max(int(limit), 1), 50)
    key = f"jpl:fireball:{safe_limit}"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached
    try:
        raw = await _fetch_json(
            "https://ssd-api.jpl.nasa.gov/fireball.api",
            params={"limit": safe_limit},
            timeout=15,
        )
        fields = raw.get("fields") or []
        items = []
        for row in raw.get("data") or []:
            d = dict(zip(fields, row))
            items.append(
                {
                    "date": d.get("date"),
                    "energy_j_e10": _num(d.get("energy")),
                    "impact_energy_kt": _num(d.get("impact-e")),
                    "lat": d.get("lat"),
                    "lat_dir": d.get("lat-dir"),
                    "lon": d.get("lon"),
                    "lon_dir": d.get("lon-dir"),
                    "altitude_km": _num(d.get("alt")),
                    "velocity_km_s": _num(d.get("vel")),
                }
            )
        result = {"status": "Success", "source": "NASA JPL Fireball", "count": len(items), "items": items}
        return await asyncio.to_thread(_cache_set, key, "NASA JPL Fireball", result, 43200)
    except Exception as exc:
        logger.warning("JPL Fireball failed: %s", exc)
        stale = await asyncio.to_thread(_cache_get_stale, key)
        if stale:
            return stale
        return {"status": "Unavailable", "source": "NASA JPL Fireball", "items": [], "message": str(exc)}


# ---------------------------------------------------------------------------
# 7. NASA EONET v3 Events (No API key!)
# ---------------------------------------------------------------------------
async def fetch_eonet_events(limit: int = 10) -> dict:
    safe_limit = min(max(int(limit), 1), 30)
    key = f"nasa:eonet:{safe_limit}"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached
    try:
        raw = await _fetch_json(
            "https://eonet.gsfc.nasa.gov/api/v3/events",
            params={"status": "open", "limit": safe_limit},
            timeout=15,
        )
        items = []
        for ev in raw.get("events") or []:
            cats = [c.get("title") for c in (ev.get("categories") or []) if c.get("title")]
            geoms = ev.get("geometry") or []
            latest = geoms[-1] if geoms else {}
            items.append(
                {
                    "id": ev.get("id"),
                    "title": ev.get("title"),
                    "categories": cats,
                    "date": (latest.get("date") or "")[:10],
                    "coordinates": latest.get("coordinates"),
                    "link": ev.get("link"),
                }
            )
        result = {"status": "Success", "source": "NASA EONET v3", "items": items}
        return await asyncio.to_thread(_cache_set, key, "NASA EONET v3", result, 3600)
    except Exception as exc:
        logger.warning("NASA EONET failed: %s", exc)
        stale = await asyncio.to_thread(_cache_get_stale, key)
        if stale:
            return stale
        return {"status": "Unavailable", "source": "NASA EONET v3", "items": [], "message": str(exc)}


# ---------------------------------------------------------------------------
# 8. Open Notify Live ISS Position (No API key!)
# ---------------------------------------------------------------------------
async def fetch_iss_position() -> dict:
    key = "open-notify:iss"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached
    try:
        raw = await _fetch_json("http://api.open-notify.org/iss-now.json", timeout=10)
        pos = raw.get("iss_position") or {}
        result = {
            "status": "Success",
            "source": "Open Notify ISS",
            "timestamp": raw.get("timestamp"),
            "latitude": _num(pos.get("latitude")),
            "longitude": _num(pos.get("longitude")),
        }
        return await asyncio.to_thread(_cache_set, key, "Open Notify ISS", result, 10)
    except Exception as exc:
        logger.warning("ISS fetch failed: %s", exc)
        stale = await asyncio.to_thread(_cache_get_stale, key)
        if stale:
            return stale
        return {"status": "Unavailable", "source": "Open Notify ISS", "message": str(exc)}


# ---------------------------------------------------------------------------
# 9. NASA JPL Horizons Ephemeris (with graceful fallback)
# ---------------------------------------------------------------------------
async def fetch_horizons_ephemeris(planet_name: str) -> dict:
    pid = HORIZONS_IDS.get((planet_name or "").strip().lower())
    if not pid:
        return {"status": "NotFound", "message": f"Unknown Solar System body: {planet_name}"}
    now = _now_utc()
    start = now.strftime("%Y-%m-%d")
    stop = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    key = f"jpl:horizons:{pid}:{start}"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached
    try:
        raw = await _fetch_json(
            "https://ssd.jpl.nasa.gov/api/horizons.api",
            params={
                "format": "json",
                "COMMAND": f"'{pid}'",
                "OBJ_DATA": "'NO'",
                "MAKE_EPHEM": "'YES'",
                "EPHEM_TYPE": "'VECTORS'",
                "CENTER": "'@sun'",
                "START_TIME": f"'{start}'",
                "STOP_TIME": f"'{stop}'",
                "STEP_SIZE": "'1 d'",
                "VEC_TABLE": "'2'",
                "OUT_UNITS": "'AU-D'",
            },
            timeout=15,
        )
        text = raw.get("result") or ""
        marker_start = text.find("$$SOE")
        marker_end = text.find("$$EOE")
        snippet = text[marker_start + 5 : marker_end].strip() if marker_start != -1 and marker_end != -1 else ""
        result = {
            "status": "Success" if snippet else "Partial",
            "source": "NASA JPL Horizons",
            "planet": planet_name.title(),
            "epoch": start,
            "vector_excerpt": snippet[:600],
        }
        return await asyncio.to_thread(_cache_set, key, "NASA JPL Horizons", result, 43200)
    except Exception as exc:
        logger.warning("JPL Horizons failed for %s: %s", planet_name, exc)
        return {"status": "Unavailable", "source": "NASA JPL Horizons", "planet": planet_name.title(), "message": str(exc)}


# ---------------------------------------------------------------------------
# 10. SIMBAD TAP Lookup (No API key!)
# ---------------------------------------------------------------------------
async def fetch_simbad_object(name: str) -> dict:
    clean = (name or "").replace("'", "").strip()[:100]
    if not clean:
        return {"status": "NotFound", "message": "Object name is required"}
    key = f"simbad:{clean.lower()}"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached
    adql = (
        "SELECT TOP 1 main_id, otype, ra, dec, sp_type "
        f"FROM basic WHERE main_id = '{clean}'"
    )
    try:
        raw = await _fetch_json(
            "https://simbad.cds.unistra.fr/simbad/sim-tap/sync",
            params={"request": "doQuery", "lang": "adql", "format": "json", "query": adql},
            timeout=15,
        )
        meta = [m.get("name") for m in (raw.get("metadata") or [])]
        rows = raw.get("data") or []
        if not rows:
            return {"status": "NotFound", "source": "SIMBAD TAP", "message": f"No exact SIMBAD match for '{clean}'"}
        obj = dict(zip(meta, rows[0]))
        result = {"status": "Success", "source": "SIMBAD TAP", "data": obj}
        return await asyncio.to_thread(_cache_set, key, "SIMBAD TAP", result, 86400)
    except Exception as exc:
        logger.warning("SIMBAD query failed for %s: %s", clean, exc)
        return {"status": "Unavailable", "source": "SIMBAD TAP", "message": str(exc)}
