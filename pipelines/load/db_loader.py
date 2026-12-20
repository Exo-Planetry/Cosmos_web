"""Transactional, idempotent SQLAlchemy database loaders for COSMOS ETL."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from app.db.database import SessionLocal, init_db
from app.db.models import (
    AtmosphericSpectrum,
    DataQualityResult,
    DataSource,
    ImageAsset,
    IngestionRun,
    MolecularEvidence,
    ObjectAlias,
    Planet,
    SolarSystemBody,
    Star,
    TessCandidate,
)
from pipelines.transform.units import safe_float


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clean_json_dict(d: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in d.items():
        if v is None:
            out[k] = None
        elif isinstance(v, float) and not math.isfinite(v):
            out[k] = None
        elif isinstance(v, (str, int, float, bool, list, dict)):
            out[k] = v
        else:
            out[k] = str(v)
    return out


def sync_data_sources(registry: dict[str, Any]) -> int:
    init_db()
    sources = registry.get("sources", {})
    with SessionLocal() as db:
        for sid, cfg in sources.items():
            rec = db.get(DataSource, sid) or DataSource(source_id=sid)
            rec.provider = str(cfg.get("provider", "Unknown"))
            rec.module = str(cfg.get("module", "general"))
            rec.source_type = str(cfg.get("type", "unknown"))
            rec.endpoint = cfg.get("endpoint")
            rec.local_snapshot = cfg.get("local_snapshot")
            rec.refresh_hours = int(cfg.get("refresh_hours", 24))
            rec.storage_strategy = str(cfg.get("storage", "database"))
            rec.license = cfg.get("license")
            rec.attribution = cfg.get("attribution")
            rec.metadata_json = json.dumps(cfg, default=str)
            db.add(rec)
        db.commit()
    return len(sources)


def record_ingestion_run(metrics: dict[str, Any], quality: dict[str, Any] | None = None) -> str:
    init_db()
    with SessionLocal() as db:
        run = IngestionRun(
            run_id=metrics["run_id"],
            pipeline_name=metrics["pipeline_name"],
            source_id=metrics.get("source_id"),
            started_at=metrics["started_at"],
            finished_at=metrics.get("finished_at"),
            duration_seconds=metrics.get("duration_seconds"),
            status=metrics["status"],
            records_extracted=int(metrics.get("records_extracted", 0)),
            records_validated=int(metrics.get("records_validated", 0)),
            records_rejected=int(metrics.get("records_rejected", 0)),
            records_inserted=int(metrics.get("records_inserted", 0)),
            records_updated=int(metrics.get("records_updated", 0)),
            records_unchanged=int(metrics.get("records_unchanged", 0)),
            bytes_downloaded=int(metrics.get("bytes_downloaded", 0)),
            cache_hits=int(metrics.get("cache_hits", 0)),
            cache_misses=int(metrics.get("cache_misses", 0)),
            retry_count=int(metrics.get("retry_count", 0)),
            dataset_version=metrics.get("dataset_version"),
            error_summary=metrics.get("error_summary"),
        )
        db.merge(run)
        if quality:
            db.add(
                DataQualityResult(
                    run_id=metrics["run_id"],
                    dataset_name=quality["dataset_name"],
                    passed=bool(quality.get("passed", True)),
                    rows_total=int(quality.get("rows_total", 0)),
                    rows_valid=int(quality.get("rows_valid", 0)),
                    rows_quarantined=int(quality.get("rows_quarantined", 0)),
                    rows_flagged=int(quality.get("rows_flagged", 0)),
                    details_json=json.dumps(quality, default=str),
                )
            )
        sid = metrics.get("source_id")
        if sid:
            src = db.get(DataSource, sid)
            if src:
                src.last_status = metrics["status"]
                if metrics.get("dataset_version"):
                    src.dataset_version = metrics["dataset_version"]
                if metrics.get("checksum"):
                    src.last_checksum = metrics["checksum"]
                src.last_refreshed_at = metrics.get("finished_at") or _now()
        db.commit()
    return metrics["run_id"]


def upsert_planets_batch(rows: list[dict[str, Any]], source: str = "NASA PSCompPars") -> tuple[int, int]:
    init_db()
    inserted = updated = 0
    with SessionLocal() as db:
        existing = {p.name: p for p in db.scalars(select(Planet)).all()}
        for row in rows:
            name = str(row.get("pl_name") or "").strip()
            if not name:
                continue
            p = existing.get(name)
            is_new = p is None
            if is_new:
                p = Planet(name=name)
                existing[name] = p
                inserted += 1
            else:
                updated += 1
            p.host_star = row.get("hostname") or p.host_star
            p.radius_earth = safe_float(row.get("pl_rade"))
            # Preserve pl_bmasse as pl_masse only alongside explicit pl_bmassprov in payload_json
            p.mass_earth = safe_float(row.get("pl_bmasse")) or safe_float(row.get("pl_masse"))
            p.orbital_period_days = safe_float(row.get("pl_orbper"))
            p.equilibrium_temp_k = safe_float(row.get("equilibrium_temp_k")) or safe_float(row.get("pl_eqt"))
            p.stellar_flux = safe_float(row.get("incident_flux_earth")) or safe_float(row.get("pl_insol"))
            p.source = source
            p.payload_json = json.dumps(_clean_json_dict(row), default=str)
            db.add(p)
        db.commit()
    return inserted, updated


def upsert_stars_batch(rows: list[dict[str, Any]], source: str = "NASA stellarhosts") -> tuple[int, int]:
    init_db()
    inserted = updated = 0
    now = _now()
    with SessionLocal() as db:
        existing = {s.hostname: s for s in db.scalars(select(Star)).all()}
        for row in rows:
            host = str(row.get("hostname") or "").strip()
            if not host:
                continue
            s = existing.get(host)
            if s is None:
                s = Star(hostname=host)
                existing[host] = s
                inserted += 1
            else:
                updated += 1
            s.sy_name = row.get("sy_name") or s.sy_name
            s.sy_snum = int(row["sy_snum"]) if safe_float(row.get("sy_snum")) is not None else s.sy_snum
            s.sy_pnum = int(row["sy_pnum"]) if safe_float(row.get("sy_pnum")) is not None else s.sy_pnum
            s.spectral_type = row.get("st_spectype") or s.spectral_type
            s.st_teff_k = safe_float(row.get("st_teff"))
            s.st_rad_solar = safe_float(row.get("st_rad"))
            s.st_mass_solar = safe_float(row.get("st_mass"))
            s.st_met_dex = safe_float(row.get("st_met"))
            s.st_logg = safe_float(row.get("st_logg"))
            s.st_lum_solar = safe_float(row.get("st_lum_solar"))
            s.sy_dist_pc = safe_float(row.get("sy_dist"))
            s.ra_deg = safe_float(row.get("ra"))
            s.dec_deg = safe_float(row.get("dec"))
            s.source = source
            s.payload_json = json.dumps(_clean_json_dict(row), default=str)
            s.updated_at = now
            db.add(s)
        db.commit()
    return inserted, updated


def upsert_aliases_batch(rows: list[dict[str, Any]]) -> tuple[int, int]:
    init_db()
    inserted = unchanged = 0
    with SessionLocal() as db:
        existing = {
            (a.entity_type, a.id_system, a.external_id): a
            for a in db.scalars(select(ObjectAlias)).all()
        }
        for row in rows:
            key = (row["entity_type"], row["id_system"], row["external_id"])
            if key in existing:
                unchanged += 1
                continue
            db.add(
                ObjectAlias(
                    canonical_name=row["canonical_name"],
                    canonical_key=row["canonical_key"],
                    entity_type=row["entity_type"],
                    id_system=row["id_system"],
                    external_id=row["external_id"],
                    source=row["source"],
                )
            )
            inserted += 1
        db.commit()
    return inserted, unchanged


def upsert_tess_batch(rows: list[dict[str, Any]]) -> tuple[int, int]:
    init_db()
    inserted = updated = 0
    now = _now()
    with SessionLocal() as db:
        existing = {t.toi: t for t in db.scalars(select(TessCandidate)).all()}
        for row in rows:
            toi = str(row.get("toi") or "").strip()
            if not toi:
                continue
            rec = existing.get(toi)
            if rec is None:
                rec = TessCandidate(toi=toi)
                existing[toi] = rec
                inserted += 1
            else:
                updated += 1
            rec.tid = str(row["tid"]).split(".")[0] if row.get("tid") not in (None, "") else rec.tid
            rec.pl_name = f"TOI-{toi}"
            rec.disposition = str(row.get("tfopwg_disp") or "PC").strip()
            rec.orbital_period_days = safe_float(row.get("pl_orbper"))
            rec.radius_earth = safe_float(row.get("pl_rade"))
            rec.equilibrium_temp_k = safe_float(row.get("pl_eqt"))
            rec.stellar_flux = safe_float(row.get("pl_insol"))
            rec.transit_depth_ppm = safe_float(row.get("pl_trandep"))
            rec.stellar_teff_k = safe_float(row.get("st_teff"))
            rec.esi_score = safe_float(row.get("esi_score"))
            rec.hz_class = row.get("hz_class")
            rec.payload_json = json.dumps(_clean_json_dict(row), default=str)
            rec.fetched_at = now
            db.add(rec)
        db.commit()
    return inserted, updated


def upsert_spectra_batch(rows: list[dict[str, Any]]) -> tuple[int, int]:
    init_db()
    inserted = updated = 0
    now = _now()
    with SessionLocal() as db:
        existing = {s.spectrum_key: s for s in db.scalars(select(AtmosphericSpectrum)).all()}
        for row in rows:
            key = row["spectrum_key"]
            rec = existing.get(key)
            if rec is None:
                rec = AtmosphericSpectrum(spectrum_key=key)
                existing[key] = rec
                inserted += 1
            else:
                updated += 1
            rec.planet_name = row["planet_name"]
            rec.spec_type = row["spec_type"]
            rec.authors = row.get("authors")
            n_pts = safe_float(row.get("num_datapoints"))
            rec.num_datapoints = int(n_pts) if n_pts is not None else None
            rec.instrument = row.get("instrument")
            rec.facility = row.get("facility")
            rec.min_wavelength_um = safe_float(row.get("min_wavelength_um"))
            rec.max_wavelength_um = safe_float(row.get("max_wavelength_um"))
            rec.min_tranmid_bjd = safe_float(row.get("min_tranmid_bjd"))
            rec.max_tranmid_bjd = safe_float(row.get("max_tranmid_bjd"))
            rec.note = row.get("note")
            rec.source = row.get("source", "NASA Atmospheric Spectroscopy")
            rec.retrieved_at = now
            db.add(rec)
        db.commit()
    return inserted, updated


def upsert_molecular_evidence(rows: list[dict[str, Any]]) -> tuple[int, int]:
    init_db()
    inserted = updated = 0
    now = _now()
    with SessionLocal() as db:
        existing = {
            (m.planet_name, m.molecule, m.instrument or ""): m
            for m in db.scalars(select(MolecularEvidence)).all()
        }
        for row in rows:
            key = (row["planet_name"], row["molecule"], row.get("instrument") or "")
            rec = existing.get(key)
            if rec is None:
                rec = MolecularEvidence(
                    planet_name=row["planet_name"],
                    molecule=row["molecule"],
                    instrument=row.get("instrument") or "",
                )
                existing[key] = rec
                inserted += 1
            else:
                updated += 1
            rec.evidence_status = row["evidence_status"]
            rec.abundance = safe_float(row.get("abundance"))
            rec.abundance_unit = row.get("abundance_unit")
            rec.uncertainty = row.get("uncertainty")
            rec.publication_doi = row.get("publication_doi")
            rec.source_url = row.get("source_url")
            rec.interpretation = row.get("interpretation")
            rec.abiotic_alternatives = row.get("abiotic_alternatives")
            rec.retrieved_at = now
            db.add(rec)
        db.commit()
    return inserted, updated


def upsert_solar_system_bodies(bodies: list[dict[str, Any]], snapshot_date: str) -> tuple[int, int]:
    init_db()
    inserted = updated = 0
    with SessionLocal() as db:
        existing = {b.body_id: b for b in db.scalars(select(SolarSystemBody)).all()}
        for b in bodies:
            bid = str(b["body_id"])
            rec = existing.get(bid)
            if rec is None:
                rec = SolarSystemBody(body_id=bid)
                existing[bid] = rec
                inserted += 1
            else:
                updated += 1
            rec.name = b["name"]
            rec.body_type = b["body_type"]
            rec.parent_body_id = b.get("parent_body_id")
            rec.jpl_horizons_id = b.get("jpl_horizons_id")
            rec.mass_earth = safe_float(b.get("mass_earth"))
            rec.radius_earth = safe_float(b.get("radius_earth"))
            rec.mean_radius_km = safe_float(b.get("mean_radius_km"))
            rec.density_g_cm3 = safe_float(b.get("density_g_cm3"))
            rec.surface_gravity_m_s2 = safe_float(b.get("surface_gravity_m_s2"))
            rec.escape_velocity_km_s = safe_float(b.get("escape_velocity_km_s"))
            rec.semi_major_axis_au = safe_float(b.get("semi_major_axis_au"))
            rec.orbital_period_days = safe_float(b.get("orbital_period_days"))
            rec.eccentricity = safe_float(b.get("eccentricity"))
            rec.sidereal_rotation_hours = safe_float(b.get("sidereal_rotation_hours"))
            rec.solar_day_hours = safe_float(b.get("solar_day_hours"))
            rec.mean_temperature_k = safe_float(b.get("mean_temperature_k"))
            rec.known_moons_snapshot = int(b.get("known_moons_snapshot", 0))
            rec.atmosphere_json = json.dumps(b.get("atmosphere", {}))
            rec.composition = b.get("composition")
            rec.reference_url = b.get("reference_url")
            rec.snapshot_date = snapshot_date
            rec.source = "NASA JPL Physical Parameters & NSSDC Planetary Fact Sheets"
            db.add(rec)
        db.commit()
    return inserted, updated


def upsert_image_assets(assets: list[dict[str, Any]]) -> tuple[int, int]:
    init_db()
    inserted = updated = 0
    now = _now()
    with SessionLocal() as db:
        existing = {a.asset_id: a for a in db.scalars(select(ImageAsset)).all()}
        for a in assets:
            aid = a["asset_id"]
            rec = existing.get(aid)
            if rec is None:
                rec = ImageAsset(asset_id=aid)
                existing[aid] = rec
                inserted += 1
            else:
                updated += 1
            rec.object_name = a["object_name"]
            rec.object_type = a["object_type"]
            rec.title = a["title"]
            rec.description = a.get("description")
            rec.provider = a["provider"]
            rec.source_page_url = a.get("source_page_url")
            rec.original_image_url = a.get("original_image_url")
            rec.thumbnail_url = a.get("thumbnail_url")
            rec.local_path = a.get("local_path")
            rec.mime_type = a.get("mime_type")
            rec.credit = a.get("credit")
            rec.license = a.get("license")
            rec.image_type = a["image_type"]
            rec.is_artist_concept = bool(a.get("is_artist_concept", False))
            rec.retrieved_at = now
            rec.checksum = a.get("checksum")
            db.add(rec)
        db.commit()
    return inserted, updated
