"""Parameterized, bounded domain repositories for COSMOS / HEES."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any, Optional

from sqlalchemy import func, select, text

from app.db.database import SessionLocal
from app.db.models import (
    AtmosphericSpectrum,
    DatasetVersion,
    DetectionMethod,
    ImageAsset,
    MLDataset,
    ModelVersion,
    MolecularEvidence,
    Molecule,
    Planet,
    SolarSystemBody,
    Star,
)


class ExoplanetRepository:
    @staticmethod
    def list_keyset(
        cursor_id: int = 0,
        limit: int = 50,
        query: Optional[str] = None,
        min_temp_k: Optional[float] = None,
        max_temp_k: Optional[float] = None,
    ) -> dict[str, Any]:
        safe_limit = min(max(int(limit), 1), 200)
        with SessionLocal() as db:
            stmt = select(Planet).where(Planet.id > max(0, int(cursor_id)))
            if query:
                stmt = stmt.where(Planet.name.ilike(f"%{query.strip()}%"))
            if min_temp_k is not None:
                stmt = stmt.where(Planet.equilibrium_temp_k >= float(min_temp_k))
            if max_temp_k is not None:
                stmt = stmt.where(Planet.equilibrium_temp_k <= float(max_temp_k))
            rows = db.scalars(stmt.order_by(Planet.id.asc()).limit(safe_limit + 1)).all()
            has_more = len(rows) > safe_limit
            page = rows[:safe_limit]
            items = [
                {
                    "id": p.id,
                    "name": p.name,
                    "host_star": p.host_star,
                    "radius_earth": p.radius_earth,
                    "mass_earth": p.mass_earth,
                    "orbital_period_days": p.orbital_period_days,
                    "equilibrium_temp_k": p.equilibrium_temp_k,
                    "stellar_flux": p.stellar_flux,
                    "source": p.source,
                }
                for p in page
            ]
            next_cursor = page[-1].id if (has_more and page) else None
        return {"data": items, "next_cursor": next_cursor, "has_more": has_more, "limit": safe_limit}

    @staticmethod
    def get_details(name_or_id: str) -> Optional[dict[str, Any]]:
        key = str(name_or_id).strip()
        with SessionLocal() as db:
            p = db.get(Planet, int(key)) if key.isdigit() else db.scalar(select(Planet).where(Planet.name.ilike(key)))
            if not p:
                return None
            payload = json.loads(p.payload_json) if p.payload_json else {}
            host = db.scalar(select(Star).where(Star.hostname == p.host_star)) if p.host_star else None
            return {
                "id": p.id,
                "name": p.name,
                "host_star": p.host_star,
                "radius_earth": p.radius_earth,
                "mass_earth": p.mass_earth,
                "orbital_period_days": p.orbital_period_days,
                "equilibrium_temp_k": p.equilibrium_temp_k,
                "stellar_flux": p.stellar_flux,
                "source": p.source,
                "mass_provenance_class": payload.get("mass_provenance_class"),
                "density_g_cm3": payload.get("density_g_cm3"),
                "surface_gravity_m_s2": payload.get("surface_gravity_m_s2"),
                "escape_velocity_km_s": payload.get("escape_velocity_km_s"),
                "hz_class": payload.get("hz_class"),
                "esi_score": payload.get("esi_score"),
                "host_star_details": (
                    {
                        "hostname": host.hostname,
                        "spectral_type": host.spectral_type,
                        "st_teff_k": host.st_teff_k,
                        "st_rad_solar": host.st_rad_solar,
                        "st_mass_solar": host.st_mass_solar,
                        "st_lum_solar": host.st_lum_solar,
                        "sy_dist_pc": host.sy_dist_pc,
                    }
                    if host
                    else None
                ),
            }

    @staticmethod
    def get_host_stars(name_or_id: str) -> Optional[list[dict[str, Any]]]:
        details = ExoplanetRepository.get_details(name_or_id)
        if not details:
            return None
        return [details["host_star_details"]] if details.get("host_star_details") else []

    @staticmethod
    def get_spectra(name_or_id: str) -> Optional[list[dict[str, Any]]]:
        key = str(name_or_id).strip()
        with SessionLocal() as db:
            p = db.get(Planet, int(key)) if key.isdigit() else db.scalar(select(Planet).where(Planet.name.ilike(key)))
            pname = p.name if p else key
            rows = db.scalars(
                select(AtmosphericSpectrum).where(AtmosphericSpectrum.planet_name.ilike(pname)).limit(200)
            ).all()
            if not p and not rows:
                return None
            return [
                {
                    "spectrum_key": r.spectrum_key,
                    "planet_name": r.planet_name,
                    "spec_type": r.spec_type,
                    "instrument": r.instrument,
                    "facility": r.facility,
                    "authors": r.authors,
                    "num_datapoints": r.num_datapoints,
                    "min_wavelength_um": r.min_wavelength_um,
                    "max_wavelength_um": r.max_wavelength_um,
                    "note": r.note,
                }
                for r in rows
            ]

    @staticmethod
    def get_molecular_evidence(name_or_id: str) -> Optional[list[dict[str, Any]]]:
        key = str(name_or_id).strip()
        with SessionLocal() as db:
            p = db.get(Planet, int(key)) if key.isdigit() else db.scalar(select(Planet).where(Planet.name.ilike(key)))
            pname = p.name if p else key
            rows = db.scalars(
                select(MolecularEvidence).where(MolecularEvidence.planet_name.ilike(pname)).limit(100)
            ).all()
            if not p and not rows:
                return None
            return [
                {
                    "planet_name": r.planet_name,
                    "molecule": r.molecule,
                    "evidence_status": r.evidence_status,
                    "abundance": r.abundance,
                    "abundance_unit": r.abundance_unit,
                    "uncertainty": r.uncertainty,
                    "instrument": r.instrument,
                    "publication_doi": r.publication_doi,
                    "interpretation": r.interpretation,
                    "abiotic_alternatives": r.abiotic_alternatives,
                }
                for r in rows
            ]


class SolarSystemRepository:
    @staticmethod
    def _serialize(r: SolarSystemBody) -> dict[str, Any]:
        return {
            "body_id": r.body_id,
            "name": r.name,
            "body_type": r.body_type,
            "parent_body_id": r.parent_body_id,
            "jpl_horizons_id": r.jpl_horizons_id,
            "mass_earth": r.mass_earth,
            "radius_earth": r.radius_earth,
            "mean_radius_km": r.mean_radius_km,
            "density_g_cm3": r.density_g_cm3,
            "surface_gravity_m_s2": r.surface_gravity_m_s2,
            "escape_velocity_km_s": r.escape_velocity_km_s,
            "semi_major_axis_au": r.semi_major_axis_au,
            "orbital_period_days": r.orbital_period_days,
            "eccentricity": r.eccentricity,
            "sidereal_rotation_hours": r.sidereal_rotation_hours,
            "solar_day_hours": r.solar_day_hours,
            "mean_temperature_k": r.mean_temperature_k,
            "known_moons_snapshot": r.known_moons_snapshot,
            "atmosphere": json.loads(r.atmosphere_json) if r.atmosphere_json else {},
            "composition": r.composition,
            "reference_url": r.reference_url,
            "snapshot_date": r.snapshot_date,
            "source": r.source,
        }

    @staticmethod
    def get_body(body_id_or_name: str) -> Optional[dict[str, Any]]:
        key = str(body_id_or_name).strip()
        with SessionLocal() as db:
            r = db.get(SolarSystemBody, key) or db.scalar(
                select(SolarSystemBody).where(SolarSystemBody.name.ilike(key))
            )
            return SolarSystemRepository._serialize(r) if r else None

    @staticmethod
    def get_moons(body_id_or_name: str) -> Optional[list[dict[str, Any]]]:
        body = SolarSystemRepository.get_body(body_id_or_name)
        if not body:
            return None
        with SessionLocal() as db:
            rows = db.scalars(
                select(SolarSystemBody)
                .where(SolarSystemBody.parent_body_id == body["body_id"], SolarSystemBody.body_type == "moon")
                .order_by(SolarSystemBody.mean_radius_km.desc().nulls_last())
            ).all()
            return [SolarSystemRepository._serialize(r) for r in rows]

    @staticmethod
    def get_images(body_id_or_name: str) -> Optional[list[dict[str, Any]]]:
        body = SolarSystemRepository.get_body(body_id_or_name)
        if not body:
            return None
        with SessionLocal() as db:
            rows = db.scalars(
                select(ImageAsset).where(ImageAsset.object_name.ilike(body["name"]))
            ).all()
            return [
                {
                    "asset_id": a.asset_id,
                    "title": a.title,
                    "provider": a.provider,
                    "original_image_url": a.original_image_url,
                    "thumbnail_url": a.thumbnail_url,
                    "credit": a.credit,
                    "license": a.license,
                    "image_type": a.image_type,
                    "is_artist_concept": a.is_artist_concept,
                }
                for a in rows
            ]


class MetadataRepository:
    @staticmethod
    def completeness() -> dict[str, Any]:
        with SessionLocal() as db:
            row = db.execute(text("SELECT * FROM v_catalog_completeness")).mappings().first()
            return dict(row) if row else {}

    @staticmethod
    def freshness() -> list[dict[str, Any]]:
        with SessionLocal() as db:
            rows = db.execute(text("SELECT * FROM v_data_freshness ORDER BY source_id")).mappings().all()
            return [dict(r) for r in rows]

    @staticmethod
    def discoveries() -> dict[str, Any]:
        methods: Counter[str] = Counter()
        years: Counter[int] = Counter()
        with SessionLocal() as db:
            for (raw,) in db.execute(select(Planet.payload_json)).all():
                if not raw:
                    continue
                try:
                    p = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if p.get("discoverymethod"):
                    methods[str(p["discoverymethod"])] += 1
                yr = p.get("disc_year")
                if yr is not None:
                    try:
                        y_int = int(float(yr))
                        if 1990 <= y_int <= 2100:
                            years[y_int] += 1
                    except (TypeError, ValueError):
                        pass
        return {
            "by_method": [{"method": m, "count": int(c)} for m, c in methods.most_common()],
            "by_year": [{"year": y, "count": int(years[y])} for y in sorted(years.keys())],
        }

    @staticmethod
    def detection_methods() -> list[dict[str, Any]]:
        with SessionLocal() as db:
            rows = db.scalars(select(DetectionMethod).order_by(DetectionMethod.method_key)).all()
            return [
                {
                    "method_key": r.method_key,
                    "method_name": r.method_name,
                    "description": r.description,
                    "required_inputs": json.loads(r.required_inputs_json) if r.required_inputs_json else [],
                    "is_supported": r.is_supported,
                }
                for r in rows
            ]

    @staticmethod
    def molecules() -> list[dict[str, Any]]:
        with SessionLocal() as db:
            rows = db.scalars(select(Molecule).order_by(Molecule.chemical_formula)).all()
            return [
                {
                    "chemical_formula": r.chemical_formula,
                    "molecule_name": r.molecule_name,
                    "molecular_mass_u": r.molecular_mass_u,
                    "description": r.description,
                    "scientific_relevance": r.scientific_relevance,
                    "abiotic_context": r.abiotic_context,
                    "diagnostic_bands_um": r.diagnostic_bands_um,
                }
                for r in rows
            ]

    @staticmethod
    def dataset_versions() -> list[dict[str, Any]]:
        with SessionLocal() as db:
            rows = db.scalars(select(DatasetVersion).order_by(DatasetVersion.source_id, DatasetVersion.retrieved_at.desc())).all()
            return [
                {
                    "source_id": r.source_id,
                    "dataset_name": r.dataset_name,
                    "version": r.version,
                    "file_format": r.file_format,
                    "size_bytes": r.size_bytes,
                    "row_count": r.row_count,
                    "checksum_sha256": r.checksum_sha256,
                    "validation_status": r.validation_status,
                    "retrieved_at": r.retrieved_at.isoformat() if r.retrieved_at else None,
                }
                for r in rows
            ]

    @staticmethod
    def ml_datasets() -> list[dict[str, Any]]:
        with SessionLocal() as db:
            rows = db.scalars(select(MLDataset).order_by(MLDataset.dataset_name)).all()
            return [
                {
                    "dataset_name": r.dataset_name,
                    "dataset_version": r.dataset_version,
                    "scientific_task": r.scientific_task,
                    "storage_uri": r.storage_uri,
                    "feature_schema": json.loads(r.feature_schema_json) if r.feature_schema_json else [],
                    "target_definition": r.target_definition,
                    "split_strategy": json.loads(r.split_strategy_json) if r.split_strategy_json else {},
                    "training_count": r.training_count,
                    "validation_count": r.validation_count,
                    "test_count": r.test_count,
                    "checksum_sha256": r.checksum_sha256,
                }
                for r in rows
            ]

    @staticmethod
    def model_versions() -> list[dict[str, Any]]:
        with SessionLocal() as db:
            rows = db.scalars(select(ModelVersion).order_by(ModelVersion.approval_status, ModelVersion.model_name)).all()
            return [
                {
                    "model_name": r.model_name,
                    "version": r.version,
                    "kind": r.kind,
                    "architecture": r.architecture,
                    "dataset_version": r.dataset_version_label,
                    "artifact_uri": r.artifact_uri,
                    "evaluation_metrics": json.loads(r.evaluation_metrics_json) if r.evaluation_metrics_json else {},
                    "scientific_limitations": r.scientific_limitations,
                    "approval_status": r.approval_status,
                    "trained_at": r.trained_at.isoformat() if r.trained_at else None,
                }
                for r in rows
            ]
