"""Full NASA Exoplanet Archive (IPAC/Caltech) TAP service integration.

Covers official public tables (no API key required):
- pscomppars   : Planetary Systems Composite Parameters (1 row per planet)
- ps           : Planetary Systems (all published solutions per planet)
- cumulative   : Kepler Objects of Interest (KOI) Cumulative Table
- toi          : TESS Objects of Interest (TOI)
- stellarhosts : Stellar Parameters for Planetary Host Stars
- transitspec  : Transmission Spectra metadata

Also cleans and exposes the local reference snapshots:
- data/reference/direct_imaging_catalog.csv
- data/reference/microlensing_catalog.csv
"""

import asyncio
import csv
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import func, select

from app.db.database import SessionLocal
from app.db.models import Planet
from app.science.habitability import classify_hz, compute_esi
from app.services.space_apis import _cache_get, _cache_get_stale, _cache_set, _fetch_json

TAP_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
BASE_DIR = Path(__file__).resolve().parents[2]
ALLOWED_TABLES = {"pscomppars", "cumulative", "toi", "stellarhosts"}


def _num(v: Any) -> Optional[float]:
    if v in (None, "") or isinstance(v, bool):
        return None
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def _safe_adql_str(value: str) -> str:
    return (
        (value or "")
        .replace("\\", "")
        .replace("'", "''")
        .replace(";", "")
        .replace("%", "")
        .strip()[:100]
    )


def _jd_to_utc_iso(jd: float) -> str:
    # Julian Date epoch 2440587.5 = 1970-01-01T00:00:00Z
    unix_sec = (jd - 2440587.5) * 86400.0
    dt = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=unix_sec)
    return dt.strftime("%Y-%m-%d %H:%M UTC")


def _local_stats_fallback() -> dict:
    """Compute exact real discovery statistics from local planets table (zero hardcoded counts)."""
    import json
    from collections import Counter

    methods_counter: Counter[str] = Counter()
    years_counter: Counter[int] = Counter()
    with SessionLocal() as db:
        rows = db.scalars(select(Planet)).all()
        total_planets = len(rows)
        distinct_hosts = len({p.host_star for p in rows if p.host_star})
        for p in rows:
            if not p.payload_json:
                continue
            try:
                payload = json.loads(p.payload_json)
            except json.JSONDecodeError:
                continue
            m = payload.get("discoverymethod")
            if m:
                methods_counter[str(m)] += 1
            y = _num(payload.get("disc_year"))
            if y is not None and 1990 <= int(y) <= 2100:
                years_counter[int(y)] += 1

    methods = [{"method": m, "count": int(c)} for m, c in methods_counter.most_common(10)]
    cum = 0
    years = []
    for y in sorted(years_counter.keys()):
        cnt = int(years_counter[y])
        cum += cnt
        years.append({"year": y, "count": cnt, "cumulative": cum})

    return {
        "status": "Success" if total_planets else "Unavailable",
        "freshness": "cached",
        "source": "Local COSMOS DB (exact aggregation from PSCompPars snapshot)",
        "confirmed_planets": total_planets,
        "host_stars": distinct_hosts,
        "discovery_methods": methods,
        "discoveries_by_year": years,
    }


async def fetch_archive_stats() -> dict:
    key = "nea:stats"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached
    try:
        q_totals = "select count(*) as n_planets, count(distinct hostname) as n_hosts from pscomppars"
        q_methods = (
            "select discoverymethod, count(*) as cnt from pscomppars "
            "where discoverymethod is not null group by discoverymethod order by cnt desc"
        )
        q_years = (
            "select disc_year, count(*) as cnt from pscomppars "
            "where disc_year is not null and disc_year >= 1995 group by disc_year order by disc_year asc"
        )
        totals_r, methods_r, years_r = await asyncio.gather(
            _fetch_json(TAP_URL, {"query": q_totals, "format": "json"}, timeout=20),
            _fetch_json(TAP_URL, {"query": q_methods, "format": "json"}, timeout=20),
            _fetch_json(TAP_URL, {"query": q_years, "format": "json"}, timeout=20),
        )
        tot = totals_r[0] if totals_r else {}
        methods = [
            {"method": r.get("discoverymethod"), "count": int(r.get("cnt") or 0)}
            for r in methods_r[:10]
        ]
        cum = 0
        years = []
        for r in years_r:
            y = r.get("disc_year")
            cnt = int(r.get("cnt") or 0)
            cum += cnt
            if y is not None:
                years.append({"year": int(y), "count": cnt, "cumulative": cum})

        result = {
            "status": "Success",
            "source": "NASA Exoplanet Archive (pscomppars)",
            "confirmed_planets": int(tot.get("n_planets") or cum),
            "host_stars": int(tot.get("n_hosts") or 0),
            "discovery_methods": methods,
            "discoveries_by_year": years,
        }
        return await asyncio.to_thread(_cache_set, key, "NASA TAP stats", result, 21600)
    except Exception:
        stale = await asyncio.to_thread(_cache_get_stale, key)
        if stale:
            return stale
        return await asyncio.to_thread(_local_stats_fallback)


async def fetch_koi_cumulative(
    disposition: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    safe_limit = min(max(int(limit), 1), 200)
    safe_offset = max(int(offset), 0)
    disp = (disposition or "").strip().upper()
    q_clean = _safe_adql_str(query or "")
    key = f"nea:koi:{disp}:{q_clean.lower()}:{safe_limit}:{safe_offset}"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached

    clauses = []
    if disp in {"CONFIRMED", "CANDIDATE", "FALSE POSITIVE"}:
        clauses.append(f"koi_disposition='{disp}'")
    if q_clean:
        clauses.append(f"(kepoi_name like '%{q_clean}%' or kepler_name like '%{q_clean}%')")
    where = f" where {' and '.join(clauses)}" if clauses else ""
    sql = (
        f"select top {safe_limit + safe_offset} kepoi_name,kepler_name,koi_disposition,"
        "koi_score,koi_period,koi_prad,koi_teq,koi_insol,koi_depth,koi_steff "
        f"from cumulative{where} order by koi_score desc"
    )
    try:
        rows = await _fetch_json(TAP_URL, {"query": sql, "format": "json"}, timeout=25)
        sliced = rows[safe_offset : safe_offset + safe_limit]
        out = []
        for r in sliced:
            rade = _num(r.get("koi_prad"))
            teq = _num(r.get("koi_teq"))
            insol = _num(r.get("koi_insol"))
            steff = _num(r.get("koi_steff")) or 5778.0
            out.append(
                {
                    "kepoi_name": r.get("kepoi_name"),
                    "kepler_name": r.get("kepler_name"),
                    "disposition": r.get("koi_disposition"),
                    "koi_score": _num(r.get("koi_score")),
                    "period_days": _num(r.get("koi_period")),
                    "radius_earth": rade,
                    "equilibrium_temp_k": teq,
                    "stellar_flux": insol,
                    "depth_ppm": _num(r.get("koi_depth")),
                    "esi_score": compute_esi(rade, insol, teq, None),
                    "hz_class": classify_hz(insol, teq, steff),
                }
            )
        result = {"status": "Success", "freshness": "fresh", "source": "NASA Kepler KOI cumulative", "data": out}
        return await asyncio.to_thread(_cache_set, key, "NASA TAP cumulative", result, 21600)
    except Exception:
        stale = await asyncio.to_thread(_cache_get_stale, key)
        if stale and stale.get("data"):
            return stale
        return await asyncio.to_thread(_local_koi_fallback, disp, q_clean, safe_limit, safe_offset)


def _local_koi_fallback(disp: str, q_clean: str, safe_limit: int, safe_offset: int) -> dict:
    """Serve Kepler KOI table from local processed/raw CSV when NASA TAP is unreachable."""
    candidates = [BASE_DIR / "data" / "processed" / "detection" / "kepler_koi_clean.csv"]
    raw_dir = BASE_DIR / "data" / "Kepler"
    if raw_dir.exists():
        candidates.extend(sorted(raw_dir.glob("cumulative*.csv")))
    src = next((p for p in candidates if p.exists()), None)
    if src is None:
        return {"status": "Unavailable", "freshness": "unavailable", "source": "NASA Kepler KOI cumulative", "data": []}

    ql = q_clean.lower()
    rows_out = []
    with src.open("r", encoding="utf-8", errors="ignore", newline="") as f:
        filtered_lines = (line for line in f if not line.startswith("#"))
        for r in csv.DictReader(filtered_lines):
            d_val = (r.get("koi_disposition") or "").strip().upper()
            if disp in {"CONFIRMED", "CANDIDATE", "FALSE POSITIVE"} and d_val != disp:
                continue
            kepoi = r.get("kepoi_name") or ""
            kepname = r.get("kepler_name") or ""
            if ql and ql not in kepoi.lower() and ql not in kepname.lower():
                continue
            rade = _num(r.get("koi_prad"))
            teq = _num(r.get("koi_teq"))
            insol = _num(r.get("koi_insol"))
            steff = _num(r.get("koi_steff")) or 5778.0
            rows_out.append(
                {
                    "kepoi_name": kepoi,
                    "kepler_name": kepname or None,
                    "disposition": d_val or None,
                    "koi_score": _num(r.get("koi_score")),
                    "period_days": _num(r.get("koi_period")),
                    "radius_earth": rade,
                    "equilibrium_temp_k": teq,
                    "stellar_flux": insol,
                    "depth_ppm": _num(r.get("koi_depth")),
                    "esi_score": compute_esi(rade, insol, teq, None),
                    "hz_class": classify_hz(insol, teq, steff),
                }
            )
    rows_out.sort(key=lambda x: (x["koi_score"] is None, -(x["koi_score"] or 0.0)))
    return {
        "status": "Success",
        "freshness": "cached",
        "source": f"Local Kepler KOI snapshot ({src.name})",
        "total": len(rows_out),
        "data": rows_out[safe_offset : safe_offset + safe_limit],
    }


async def fetch_stellar_hosts(
    query: Optional[str] = None,
    min_planets: int = 1,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    safe_limit = min(max(int(limit), 1), 200)
    safe_offset = max(int(offset), 0)
    min_p = max(1, min(20, int(min_planets)))
    q_clean = _safe_adql_str(query or "")
    key = f"nea:hosts:{min_p}:{q_clean.lower()}:{safe_limit}:{safe_offset}"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached

    clauses = [f"sy_pnum >= {min_p}"]
    if q_clean:
        clauses.append(f"hostname like '%{q_clean}%'")
    sql = (
        f"select top {safe_limit + safe_offset} hostname,sy_pnum,sy_snum,st_teff,"
        "st_rad,st_mass,st_met,st_logg,sy_dist "
        f"from stellarhosts where {' and '.join(clauses)} order by sy_pnum desc"
    )
    try:
        rows = await _fetch_json(TAP_URL, {"query": sql, "format": "json"}, timeout=25)
        sliced = rows[safe_offset : safe_offset + safe_limit]
        result = {"status": "Success", "freshness": "fresh", "source": "NASA Exoplanet Archive (stellarhosts)", "data": sliced}
        return await asyncio.to_thread(_cache_set, key, "NASA TAP stellarhosts", result, 21600)
    except Exception:
        stale = await asyncio.to_thread(_cache_get_stale, key)
        if stale and stale.get("data"):
            return stale
        return await asyncio.to_thread(_local_hosts_fallback, q_clean, min_p, safe_limit, safe_offset)


def _local_hosts_fallback(q_clean: str, min_p: int, safe_limit: int, safe_offset: int) -> dict:
    """Serve Stellar Hosts table from local stars DB table when NASA TAP is unreachable."""
    from app.db.models import Star

    with SessionLocal() as db:
        stmt = select(Star).where((Star.sy_pnum.is_(None)) | (Star.sy_pnum >= min_p))
        if q_clean:
            stmt = stmt.where(Star.hostname.ilike(f"%{q_clean}%"))
        rows = db.scalars(
            stmt.order_by(Star.sy_pnum.desc().nulls_last(), Star.hostname)
            .offset(safe_offset)
            .limit(safe_limit)
        ).all()
        data = [
            {
                "hostname": r.hostname,
                "sy_pnum": r.sy_pnum,
                "sy_snum": r.sy_snum,
                "st_teff": r.st_teff_k,
                "st_rad": r.st_rad_solar,
                "st_mass": r.st_mass_solar,
                "st_met": r.st_met_dex,
                "st_logg": r.st_logg,
                "sy_dist": r.sy_dist_pc,
            }
            for r in rows
        ]
    return {
        "status": "Success" if data else "Unavailable",
        "freshness": "cached",
        "source": "Local COSMOS stars table (NASA TAP fallback)",
        "data": data,
    }


async def fetch_planet_publications(pl_name: str) -> dict:
    safe = _safe_adql_str(pl_name)
    if not safe:
        return {"status": "NotFound", "data": [], "message": "Planet name required"}
    key = f"nea:ps:{safe.lower()}"
    cached = await asyncio.to_thread(_cache_get, key)
    if cached:
        return cached
    sql = (
        "select pl_name,default_flag,pl_orbper,pl_rade,pl_bmasse,pl_eqt,pl_insol,"
        "pl_orbeccen,pl_refname,pubdate "
        f"from ps where pl_name like '%{safe}%' order by default_flag desc, pubdate desc"
    )
    try:
        rows = await _fetch_json(TAP_URL, {"query": sql, "format": "json"}, timeout=20)
        result = {"status": "Success", "source": "NASA Exoplanet Archive (ps)", "data": rows[:25]}
        return await asyncio.to_thread(_cache_set, key, "NASA TAP ps", result, 43200)
    except Exception as exc:
        return {"status": "Unavailable", "source": "NASA Exoplanet Archive (ps)", "data": [], "message": str(exc)}


def _compute_upcoming_transits(
    pl_name: str,
    period_days: float,
    tranmid_jd: float,
    duration_hrs: Optional[float],
    count: int,
    source: str,
) -> dict:
    now_jd = datetime.now(timezone.utc).timestamp() / 86400.0 + 2440587.5
    if period_days <= 0:
        return {"status": "InsufficientData", "message": "Non-positive orbital period"}
    n_since = math.ceil((now_jd - tranmid_jd) / period_days)
    dur_days = (duration_hrs / 24.0) if duration_hrs and duration_hrs > 0 else 0.0
    events = []
    for i in range(max(1, min(15, count))):
        epoch = n_since + i
        mid_jd = tranmid_jd + epoch * period_days
        events.append(
            {
                "epoch": int(epoch),
                "mid_jd": round(mid_jd, 5),
                "mid_utc": _jd_to_utc_iso(mid_jd),
                "ingress_utc": _jd_to_utc_iso(mid_jd - dur_days / 2.0) if dur_days > 0 else None,
                "egress_utc": _jd_to_utc_iso(mid_jd + dur_days / 2.0) if dur_days > 0 else None,
            }
        )
    return {
        "status": "Success",
        "source": source,
        "planet": pl_name,
        "period_days": period_days,
        "reference_t0_jd": tranmid_jd,
        "duration_hrs": duration_hrs,
        "events": events,
        "note": "Predicted transit times use linear ephemeris (no TTVs applied).",
    }


async def predict_transit_ephemeris(pl_name: str, count: int = 5) -> dict:
    safe = _safe_adql_str(pl_name)
    if not safe:
        return {"status": "NotFound", "message": "Planet name required"}
    sql = (
        "select top 1 pl_name,pl_orbper,pl_tranmid,pl_trandur "
        f"from pscomppars where pl_name like '%{safe}%' and pl_tranmid is not null and pl_orbper is not null"
    )
    try:
        rows = await _fetch_json(TAP_URL, {"query": sql, "format": "json"}, timeout=15)
        if rows:
            r = rows[0]
            return _compute_upcoming_transits(
                r["pl_name"],
                float(r["pl_orbper"]),
                float(r["pl_tranmid"]),
                _num(r.get("pl_trandur")),
                count,
                "NASA Exoplanet Archive (pscomppars)",
            )
    except Exception:
        pass

    # Fallback to local cosmos.db transit_catalog snapshot
    import json

    with SessionLocal() as db:
        p = db.scalar(select(Planet).where(Planet.name.ilike(f"%{safe}%")).limit(1))
        if p and p.payload_json:
            try:
                payload = json.loads(p.payload_json)
            except json.JSONDecodeError:
                payload = {}
            per = _num(payload.get("pl_orbper")) or p.orbital_period_days
            t0 = _num(payload.get("pl_tranmid"))
            dur = _num(payload.get("pl_trandur"))
            if per and t0:
                return _compute_upcoming_transits(
                    p.name, per, t0, dur, count, "Local COSMOS reference snapshot"
                )

    # Secondary offline fallback: scan reference CSV for a row containing pl_tranmid + pl_orbper
    csv_path = BASE_DIR / "data" / "reference" / "transit_catalog.csv"
    if csv_path.exists():
        safe_lower = safe.lower()
        with csv_path.open(newline="", encoding="utf-8", errors="ignore") as f:
            for row in csv.DictReader(f):
                name = (row.get("pl_name") or "").strip()
                if safe_lower not in name.lower():
                    continue
                per = _num(row.get("pl_orbper"))
                t0 = _num(row.get("pl_tranmid"))
                dur = _num(row.get("pl_trandur"))
                if per and t0:
                    return _compute_upcoming_transits(
                        name, per, t0, dur, count, "Local NASA transit_catalog.csv snapshot"
                    )

    return {
        "status": "NotFound",
        "planet": pl_name,
        "message": "No transit ephemeris (pl_tranmid + pl_orbper) found for this target.",
    }


async def fetch_transmission_spectra(pl_name: str) -> dict:
    safe = _safe_adql_str(pl_name)
    if not safe:
        return {"status": "NotFound", "data": []}

    # Primary: local curated NASA Atmospheric Spectroscopy metadata (includes JWST/HST/ground)
    from app.db.models import AtmosphericSpectrum

    def _local_spectra():
        with SessionLocal() as db:
            rows = db.scalars(
                select(AtmosphericSpectrum)
                .where(AtmosphericSpectrum.planet_name.ilike(f"%{safe}%"))
                .limit(100)
            ).all()
            return [
                {
                    "pl_name": r.planet_name,
                    "spec_type": r.spec_type,
                    "instrument": r.instrument,
                    "facility": r.facility,
                    "authors": r.authors,
                    "num_datapoints": r.num_datapoints,
                    "min_wavelength_um": r.min_wavelength_um,
                    "max_wavelength_um": r.max_wavelength_um,
                    "min_tranmid_bjd": r.min_tranmid_bjd,
                    "max_tranmid_bjd": r.max_tranmid_bjd,
                    "note": r.note,
                    "source": r.source,
                }
                for r in rows
            ]

    local_rows = await asyncio.to_thread(_local_spectra)
    if local_rows:
        return {
            "status": "Success",
            "freshness": "cached",
            "source": "Local NASA Atmospheric Spectroscopy metadata snapshot",
            "data": local_rows,
        }

    # Secondary fallback: legacy NASA TAP transitspec table
    sql = (
        "select top 50 pl_name,instrument,facility,centralwavelng,pl_tranmid,pl_trandep,pl_refname "
        f"from transitspec where pl_name like '%{safe}%'"
    )
    try:
        rows = await _fetch_json(TAP_URL, {"query": sql, "format": "json"}, timeout=20)
        return {"status": "Success", "freshness": "fresh", "source": "NASA Exoplanet Archive (transitspec legacy)", "data": rows}
    except Exception as exc:
        return {"status": "Unavailable", "freshness": "unavailable", "source": "NASA Atmospheric Spectroscopy", "data": [], "message": str(exc)}


def load_local_reference_method(method: str, limit: int = 100) -> dict:
    """Clean, deduplicated view of local direct_imaging and microlensing reference catalogs."""
    m = (method or "").strip().lower()
    if m in ("direct_imaging", "imaging", "direct-imaging"):
        path = BASE_DIR / "data" / "reference" / "direct_imaging_catalog.csv"
        if not path.exists():
            return {"status": "NotFound", "data": []}
        seen: dict[str, dict] = {}
        with path.open(newline="", encoding="utf-8", errors="ignore") as f:
            for row in csv.DictReader(f):
                name = (row.get("plntname") or "").strip()
                if not name:
                    continue
                if name not in seen:
                    seen[name] = {
                        "pl_name": name,
                        "ra": _num(row.get("ra")),
                        "dec": _num(row.get("dec")),
                        "angular_sep_arcsec": _num(row.get("imangsep")),
                        "projected_sep_au": _num(row.get("imsep")),
                        "distance_pc": _num(row.get("imdist")),
                        "delta_hmag": _num(row.get("imdelthmag")),
                        "delta_kmag": _num(row.get("imdeltkmag")),
                    }
        items = list(seen.values())[:limit]
        return {"status": "Success", "source": "NASA Direct Imaging Reference CSV", "total": len(seen), "data": items}

    if m in ("microlensing", "lensing"):
        path = BASE_DIR / "data" / "reference" / "microlensing_catalog.csv"
        if not path.exists():
            return {"status": "NotFound", "data": []}
        seen = {}
        with path.open(newline="", encoding="utf-8", errors="ignore") as f:
            for row in csv.DictReader(f):
                name = (row.get("pl_name") or "").strip()
                if not name:
                    continue
                if name not in seen:
                    seen[name] = {
                        "pl_name": name,
                        "mass_earth": _num(row.get("pl_masse")),
                        "mass_jup": _num(row.get("pl_massj")),
                        "semi_major_axis_au": _num(row.get("pl_orbsmax")),
                        "star_mass_solar": _num(row.get("st_mass")),
                        "distance_pc": _num(row.get("sy_dist")),
                        "einstein_crossing_days": _num(row.get("ml_xtimeein")),
                        "mass_ratio": _num(row.get("ml_massratio")),
                    }
        items = list(seen.values())[:limit]
        return {"status": "Success", "source": "NASA Microlensing Reference CSV", "total": len(seen), "data": items}

    return {"status": "InvalidMethod", "data": [], "message": "Use direct_imaging or microlensing"}


async def query_archive_table(
    table: str,
    query: Optional[str] = None,
    limit: int = 30,
) -> dict:
    tbl = (table or "").strip().lower()
    if tbl not in ALLOWED_TABLES:
        raise ValueError(f"Table must be one of: {', '.join(sorted(ALLOWED_TABLES))}")
    if tbl == "cumulative":
        return await fetch_koi_cumulative(query=query, limit=limit)
    if tbl == "stellarhosts":
        return await fetch_stellar_hosts(query=query, limit=limit)
    safe_limit = min(max(int(limit), 1), 200)
    q_clean = _safe_adql_str(query or "")
    if tbl == "toi":
        where = f" where toi like '%{q_clean}%'" if q_clean else ""
        sql = f"select top {safe_limit} toi,tid,tfopwg_disp,pl_orbper,pl_rade,pl_eqt,pl_insol,pl_trandep from toi{where} order by toi desc"
    else:
        where = f" where pl_name like '%{q_clean}%'" if q_clean else ""
        sql = (
            f"select top {safe_limit} pl_name,hostname,disc_year,discoverymethod,"
            f"pl_rade,pl_bmasse,pl_eqt,pl_insol,pl_orbper,sy_dist from pscomppars{where} order by disc_year desc"
        )
    try:
        rows = await _fetch_json(TAP_URL, {"query": sql, "format": "json"}, timeout=25)
        return {"status": "Success", "source": f"NASA Exoplanet Archive ({tbl})", "data": rows}
    except Exception as exc:
        return {"status": "Unavailable", "source": f"NASA Exoplanet Archive ({tbl})", "data": [], "message": str(exc)}
