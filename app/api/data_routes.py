"""Data governance, monitoring, analytics, and enriched scientific catalog endpoints."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import func, select

from app.core.limits import check_rate_limit
from app.db.database import SessionLocal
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
from app.repositories.catalog import (
    ExoplanetRepository,
    MetadataRepository,
    SolarSystemRepository,
)

data_router = APIRouter(prefix="/api/v1", tags=["Data Governance & Scientific Catalog"])
ROOT = Path(__file__).resolve().parents[2]


@data_router.get("/data/sources")
def list_data_sources(request: Request):
    check_rate_limit(request)
    with SessionLocal() as db:
        rows = db.scalars(select(DataSource).order_by(DataSource.source_id)).all()
        data = [
            {
                "source_id": r.source_id,
                "provider": r.provider,
                "module": r.module,
                "source_type": r.source_type,
                "endpoint": r.endpoint,
                "refresh_hours": r.refresh_hours,
                "storage_strategy": r.storage_strategy,
                "license": r.license,
                "attribution": r.attribution,
                "last_status": r.last_status,
                "dataset_version": r.dataset_version,
                "last_checksum": r.last_checksum,
                "last_refreshed_at": r.last_refreshed_at.isoformat() if r.last_refreshed_at else None,
            }
            for r in rows
        ]
    return {"status": "Success", "total": len(data), "data": data}


@data_router.get("/data/status")
def data_status(request: Request):
    check_rate_limit(request)
    with SessionLocal() as db:
        counts = {
            "planets": int(db.scalar(select(func.count(Planet.id))) or 0),
            "stars": int(db.scalar(select(func.count(Star.id))) or 0),
            "object_aliases": int(db.scalar(select(func.count(ObjectAlias.id))) or 0),
            "tess_candidates": int(db.scalar(select(func.count(TessCandidate.id))) or 0),
            "atmospheric_spectra": int(db.scalar(select(func.count(AtmosphericSpectrum.id))) or 0),
            "molecular_evidence": int(db.scalar(select(func.count(MolecularEvidence.id))) or 0),
            "solar_system_bodies": int(db.scalar(select(func.count(SolarSystemBody.body_id))) or 0),
            "image_assets": int(db.scalar(select(func.count(ImageAsset.asset_id))) or 0),
            "data_sources": int(db.scalar(select(func.count(DataSource.source_id))) or 0),
            "ingestion_runs": int(db.scalar(select(func.count(IngestionRun.run_id))) or 0),
        }
    return {"status": "Success", "freshness": "cached", "table_counts": counts}


@data_router.get("/data/quality")
def data_quality(request: Request, limit: int = 25):
    check_rate_limit(request)
    safe_limit = min(max(int(limit), 1), 100)
    with SessionLocal() as db:
        rows = db.scalars(
            select(DataQualityResult).order_by(DataQualityResult.created_at.desc()).limit(safe_limit)
        ).all()
        data = [
            {
                "id": r.id,
                "run_id": r.run_id,
                "dataset_name": r.dataset_name,
                "passed": r.passed,
                "rows_total": r.rows_total,
                "rows_valid": r.rows_valid,
                "rows_quarantined": r.rows_quarantined,
                "rows_flagged": r.rows_flagged,
                "details": json.loads(r.details_json) if r.details_json else {},
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    return {"status": "Success", "total": len(data), "data": data}


@data_router.get("/data/ingestion-runs")
def ingestion_runs(request: Request, limit: int = 25):
    check_rate_limit(request)
    safe_limit = min(max(int(limit), 1), 100)
    with SessionLocal() as db:
        rows = db.scalars(
            select(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(safe_limit)
        ).all()
        data = [
            {
                "run_id": r.run_id,
                "pipeline_name": r.pipeline_name,
                "source_id": r.source_id,
                "status": r.status,
                "started_at": r.started_at.isoformat(),
                "finished_at": r.finished_at.isoformat() if r.finished_at else None,
                "duration_seconds": r.duration_seconds,
                "records_extracted": r.records_extracted,
                "records_validated": r.records_validated,
                "records_rejected": r.records_rejected,
                "records_inserted": r.records_inserted,
                "records_updated": r.records_updated,
                "dataset_version": r.dataset_version,
                "error_summary": r.error_summary,
            }
            for r in rows
        ]
    return {"status": "Success", "total": len(data), "data": data}


@data_router.get("/data/versions")
def v1_dataset_versions(request: Request):
    check_rate_limit(request)
    rows = MetadataRepository.dataset_versions()
    return {"status": "Success", "total": len(rows), "data": rows}


@data_router.get("/analytics/summary")
def analytics_summary(request: Request):
    check_rate_limit(request)
    path = ROOT / "reports" / "eda" / "eda_summary.json"
    if not path.exists():
        return {"status": "Unavailable", "message": "EDA report not yet generated. Run scripts/generate_eda.py."}
    return {"status": "Success", "data": json.loads(path.read_text(encoding="utf-8"))}


@data_router.get("/analytics/completeness")
def v1_analytics_completeness(request: Request):
    check_rate_limit(request)
    return {"status": "Success", "data": MetadataRepository.completeness()}


@data_router.get("/analytics/freshness")
def v1_analytics_freshness(request: Request):
    check_rate_limit(request)
    return {"status": "Success", "data": MetadataRepository.freshness()}


@data_router.get("/analytics/discoveries")
def v1_analytics_discoveries(request: Request):
    check_rate_limit(request)
    return {"status": "Success", "data": MetadataRepository.discoveries()}


@data_router.get("/exoplanets")
def v1_list_exoplanets(
    request: Request,
    cursor_id: int = 0,
    limit: int = 50,
    query: Optional[str] = None,
    min_temp_k: Optional[float] = None,
    max_temp_k: Optional[float] = None,
):
    check_rate_limit(request)
    res = ExoplanetRepository.list_keyset(
        cursor_id=cursor_id, limit=limit, query=query, min_temp_k=min_temp_k, max_temp_k=max_temp_k
    )
    return {"status": "Success", **res}


@data_router.get("/exoplanets/{planet_id}/stars")
def v1_exoplanet_stars(planet_id: str, request: Request):
    check_rate_limit(request)
    stars = ExoplanetRepository.get_host_stars(planet_id)
    if stars is None:
        raise HTTPException(status_code=404, detail="Exoplanet not found")
    return {"status": "Success", "data": stars}


@data_router.get("/exoplanets/{planet_id}/spectra")
def v1_exoplanet_spectra(planet_id: str, request: Request):
    check_rate_limit(request)
    rows = ExoplanetRepository.get_spectra(planet_id)
    if rows is None:
        raise HTTPException(status_code=404, detail="Exoplanet not found")
    return {"status": "Success", "total": len(rows), "data": rows}


@data_router.get("/exoplanets/{planet_id}/molecules")
def v1_exoplanet_molecules(planet_id: str, request: Request):
    check_rate_limit(request)
    rows = ExoplanetRepository.get_molecular_evidence(planet_id)
    if rows is None:
        raise HTTPException(status_code=404, detail="Exoplanet not found")
    return {
        "status": "Success",
        "disclaimer": "Molecular detections are NOT confirmed evidence of biological life.",
        "total": len(rows),
        "data": rows,
    }


@data_router.get("/exoplanets/{planet_id}")
def v1_exoplanet_detail(planet_id: str, request: Request):
    check_rate_limit(request)
    det = ExoplanetRepository.get_details(planet_id)
    if not det:
        raise HTTPException(status_code=404, detail="Exoplanet not found")
    return {"status": "Success", "data": det}


@data_router.get("/stars")
def list_stars(
    request: Request,
    query: Optional[str] = None,
    min_planets: int = 1,
    limit: int = 50,
    offset: int = 0,
):
    check_rate_limit(request)
    safe_limit = min(max(int(limit), 1), 200)
    safe_offset = max(int(offset), 0)
    with SessionLocal() as db:
        stmt = select(Star).where((Star.sy_pnum.is_(None)) | (Star.sy_pnum >= min_planets))
        count_stmt = select(func.count(Star.id)).where((Star.sy_pnum.is_(None)) | (Star.sy_pnum >= min_planets))
        if query:
            q = f"%{query.strip()}%"
            stmt = stmt.where(Star.hostname.ilike(q))
            count_stmt = count_stmt.where(Star.hostname.ilike(q))
        total = int(db.scalar(count_stmt) or 0)
        rows = db.scalars(
            stmt.order_by(Star.sy_pnum.desc().nulls_last(), Star.hostname).offset(safe_offset).limit(safe_limit)
        ).all()
        data = [
            {
                "hostname": r.hostname,
                "sy_name": r.sy_name,
                "sy_snum": r.sy_snum,
                "sy_pnum": r.sy_pnum,
                "spectral_type": r.spectral_type,
                "st_teff_k": r.st_teff_k,
                "st_rad_solar": r.st_rad_solar,
                "st_mass_solar": r.st_mass_solar,
                "st_met_dex": r.st_met_dex,
                "st_logg": r.st_logg,
                "st_lum_solar": r.st_lum_solar,
                "sy_dist_pc": r.sy_dist_pc,
                "ra_deg": r.ra_deg,
                "dec_deg": r.dec_deg,
                "source": r.source,
            }
            for r in rows
        ]
    return {"status": "Success", "total": total, "limit": safe_limit, "offset": safe_offset, "data": data}


@data_router.get("/aliases/{identifier:path}")
def resolve_alias(identifier: str, request: Request):
    check_rate_limit(request)
    raw = (identifier or "").strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Identifier is required")
    with SessionLocal() as db:
        hits = db.scalars(
            select(ObjectAlias)
            .where((ObjectAlias.external_id.ilike(raw)) | (ObjectAlias.canonical_name.ilike(raw)))
            .limit(50)
        ).all()
        if not hits:
            return {"status": "NotFound", "query": raw, "aliases": []}
        canon_names = {h.canonical_name for h in hits}
        all_aliases = db.scalars(
            select(ObjectAlias).where(ObjectAlias.canonical_name.in_(canon_names)).limit(100)
        ).all()
        data = [
            {
                "canonical_name": a.canonical_name,
                "entity_type": a.entity_type,
                "id_system": a.id_system,
                "external_id": a.external_id,
                "source": a.source,
            }
            for a in all_aliases
        ]
    return {"status": "Success", "query": raw, "canonical_names": sorted(canon_names), "aliases": data}


@data_router.get("/spectra")
def list_spectra(
    request: Request,
    planet: Optional[str] = None,
    spec_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
):
    check_rate_limit(request)
    safe_limit = min(max(int(limit), 1), 200)
    safe_offset = max(int(offset), 0)
    with SessionLocal() as db:
        stmt = select(AtmosphericSpectrum)
        count_stmt = select(func.count(AtmosphericSpectrum.id))
        if planet:
            stmt = stmt.where(AtmosphericSpectrum.planet_name.ilike(f"%{planet.strip()}%"))
            count_stmt = count_stmt.where(AtmosphericSpectrum.planet_name.ilike(f"%{planet.strip()}%"))
        if spec_type:
            stmt = stmt.where(AtmosphericSpectrum.spec_type.ilike(spec_type.strip()))
            count_stmt = count_stmt.where(AtmosphericSpectrum.spec_type.ilike(spec_type.strip()))
        total = int(db.scalar(count_stmt) or 0)
        rows = db.scalars(
            stmt.order_by(AtmosphericSpectrum.planet_name).offset(safe_offset).limit(safe_limit)
        ).all()
        data = [
            {
                "spectrum_key": r.spectrum_key,
                "planet_name": r.planet_name,
                "spec_type": r.spec_type,
                "authors": r.authors,
                "num_datapoints": r.num_datapoints,
                "instrument": r.instrument,
                "facility": r.facility,
                "min_wavelength_um": r.min_wavelength_um,
                "max_wavelength_um": r.max_wavelength_um,
                "note": r.note,
                "source": r.source,
            }
            for r in rows
        ]
    return {"status": "Success", "total": total, "limit": safe_limit, "offset": safe_offset, "data": data}


@data_router.get("/molecular-evidence")
def list_molecular_evidence(request: Request, planet: Optional[str] = None, molecule: Optional[str] = None):
    check_rate_limit(request)
    with SessionLocal() as db:
        stmt = select(MolecularEvidence)
        if planet:
            stmt = stmt.where(MolecularEvidence.planet_name.ilike(f"%{planet.strip()}%"))
        if molecule:
            stmt = stmt.where(MolecularEvidence.molecule.ilike(molecule.strip()))
        rows = db.scalars(stmt.order_by(MolecularEvidence.planet_name, MolecularEvidence.molecule)).all()
        data = [
            {
                "planet_name": r.planet_name,
                "molecule": r.molecule,
                "evidence_status": r.evidence_status,
                "abundance": r.abundance,
                "abundance_unit": r.abundance_unit,
                "uncertainty": r.uncertainty,
                "instrument": r.instrument,
                "publication_doi": r.publication_doi,
                "source_url": r.source_url,
                "interpretation": r.interpretation,
                "abiotic_alternatives": r.abiotic_alternatives,
            }
            for r in rows
        ]
    return {
        "status": "Success",
        "disclaimer": "Molecular detections are NOT confirmed evidence of biological life.",
        "total": len(data),
        "data": data,
    }


@data_router.get("/solar-system/bodies/{body_id}/moons")
def v1_solar_moons(body_id: str, request: Request):
    check_rate_limit(request)
    moons = SolarSystemRepository.get_moons(body_id)
    if moons is None:
        raise HTTPException(status_code=404, detail="Solar System body not found")
    return {"status": "Success", "total": len(moons), "data": moons}


@data_router.get("/solar-system/bodies/{body_id}/composition")
def v1_solar_composition(body_id: str, request: Request):
    check_rate_limit(request)
    body = SolarSystemRepository.get_body(body_id)
    if not body:
        raise HTTPException(status_code=404, detail="Solar System body not found")
    return {
        "status": "Success",
        "body": body["name"],
        "atmosphere": body["atmosphere"],
        "composition": body["composition"],
        "snapshot_date": body["snapshot_date"],
    }


@data_router.get("/solar-system/bodies/{body_id}/images")
def v1_solar_images(body_id: str, request: Request):
    check_rate_limit(request)
    imgs = SolarSystemRepository.get_images(body_id)
    if imgs is None:
        raise HTTPException(status_code=404, detail="Solar System body not found")
    return {"status": "Success", "total": len(imgs), "data": imgs}


@data_router.get("/solar-system/bodies/{body_id}")
def v1_solar_body_detail(body_id: str, request: Request):
    check_rate_limit(request)
    body = SolarSystemRepository.get_body(body_id)
    if not body:
        raise HTTPException(status_code=404, detail="Solar System body not found")
    return {"status": "Success", "data": body}


@data_router.get("/solar-system/bodies")
def list_solar_system_bodies(request: Request, body_type: Optional[str] = None):
    check_rate_limit(request)
    with SessionLocal() as db:
        stmt = select(SolarSystemBody)
        if body_type:
            stmt = stmt.where(SolarSystemBody.body_type == body_type.strip().lower())
        rows = db.scalars(stmt.order_by(SolarSystemBody.semi_major_axis_au.asc().nulls_last(), SolarSystemBody.name)).all()
        data = [SolarSystemRepository._serialize(r) for r in rows]
    return {
        "status": "Success",
        "total": len(data),
        "note": "Static physical reference snapshot. Query /api/space/horizons/{body} for epoch-dependent positions.",
        "data": data,
    }


@data_router.get("/assets/images")
def list_image_assets(request: Request, object_name: Optional[str] = None):
    check_rate_limit(request)
    with SessionLocal() as db:
        stmt = select(ImageAsset)
        if object_name:
            stmt = stmt.where(ImageAsset.object_name.ilike(f"%{object_name.strip()}%"))
        rows = db.scalars(stmt.order_by(ImageAsset.object_name)).all()
        data = [
            {
                "asset_id": r.asset_id,
                "object_name": r.object_name,
                "object_type": r.object_type,
                "title": r.title,
                "description": r.description,
                "provider": r.provider,
                "source_page_url": r.source_page_url,
                "original_image_url": r.original_image_url,
                "thumbnail_url": r.thumbnail_url,
                "mime_type": r.mime_type,
                "credit": r.credit,
                "license": r.license,
                "image_type": r.image_type,
                "is_artist_concept": r.is_artist_concept,
            }
            for r in rows
        ]
    return {"status": "Success", "total": len(data), "data": data}


@data_router.get("/reference/detection-methods")
def v1_detection_methods(request: Request):
    check_rate_limit(request)
    return {"status": "Success", "data": MetadataRepository.detection_methods()}


@data_router.get("/reference/molecules")
def v1_molecules(request: Request):
    check_rate_limit(request)
    return {"status": "Success", "data": MetadataRepository.molecules()}


@data_router.get("/ml/datasets")
def v1_ml_datasets(request: Request):
    check_rate_limit(request)
    rows = MetadataRepository.ml_datasets()
    return {"status": "Success", "total": len(rows), "data": rows}


@data_router.get("/ml/models")
def v1_ml_models(request: Request):
    check_rate_limit(request)
    rows = MetadataRepository.model_versions()
    return {"status": "Success", "total": len(rows), "data": rows}
