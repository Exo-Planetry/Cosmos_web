"""Modular ETL pipeline runner for all COSMOS / HEES scientific modules."""

from __future__ import annotations

import hashlib
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from app.science.habitability import classify_hz, compute_esi
from pipelines.extract.safe_extractor import load_source_registry, sha256_file
from pipelines.feature_engineering.physics_features import (
    compute_stellar_luminosity_solar,
    engineer_planet_features,
)
from pipelines.load.db_loader import (
    record_ingestion_run,
    sync_data_sources,
    upsert_aliases_batch,
    upsert_image_assets,
    upsert_molecular_evidence,
    upsert_planets_batch,
    upsert_solar_system_bodies,
    upsert_spectra_batch,
    upsert_stars_batch,
    upsert_tess_batch,
)
from pipelines.transform.cleaning import clean_catalog_dataframe, read_scientific_csv
from pipelines.transform.entity_resolution import build_alias_records
from pipelines.transform.units import (
    classify_mass_provenance,
    safe_float,
    trandep_ppm_to_fraction,
)
from pipelines.validation.validator import validate_scientific_df

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "data" / "processed"
BENCHMARKS_DIR = ROOT / "data" / "benchmarks"
ASSETS_META_DIR = ROOT / "assets" / "metadata"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _write_processed_csv(df: pd.DataFrame, rel_name: str) -> Path:
    out = PROCESSED_DIR / rel_name
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return out


def _dataset_version(path: Path) -> str:
    return sha256_file(path)[:12]


def _pick_best_star_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Keep the most complete solution per unique host star (after exact dedup)."""
    key_cols = [c for c in ("st_teff", "st_rad", "st_mass", "st_met", "st_logg", "sy_dist", "st_spectype") if c in df.columns]
    scored = df.copy()
    scored["_completeness"] = scored[key_cols].notna().sum(axis=1)
    scored = scored.sort_values(by=["hostname", "_completeness"], ascending=[True, False])
    best = scored.drop_duplicates(subset=["hostname"], keep="first").drop(columns=["_completeness"])
    return best.reset_index(drop=True)


def run_catalog_module(registry: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    results: dict[str, Any] = {}
    sources = registry["sources"]

    # 1. PSCompPars -> normalized planets table + processed CSV
    ps_path = ROOT / sources["nasa_pscomppars"]["local_snapshot"]
    started = _now()
    t0 = time.monotonic()
    raw_ps = read_scientific_csv(ps_path, comment="#")
    cleaned_ps, clean_rep = clean_catalog_dataframe(
        raw_ps, text_columns={"pl_name", "hostname", "discoverymethod", "disc_facility", "pl_bmassprov", "st_spectype"}
    )
    valid_ps, _, val_res = validate_scientific_df(
        cleaned_ps, "pscomppars", required_columns=["pl_name", "hostname"], primary_key_cols=["pl_name"]
    )

    # Enrich with physics features & explicit mass provenance
    enriched_rows: list[dict[str, Any]] = []
    for rec in valid_ps.to_dict(orient="records"):
        feats = engineer_planet_features(rec)
        rec["mass_provenance_class"] = classify_mass_provenance(rec.get("pl_bmassprov"))
        rec["stellar_luminosity_solar"] = feats["stellar_luminosity_solar"]
        rec["incident_flux_earth"] = feats["incident_flux_earth"]
        rec["equilibrium_temp_k"] = feats["equilibrium_temp_k"]
        rec["density_g_cm3"] = feats["density_g_cm3"]
        rec["surface_gravity_m_s2"] = feats["surface_gravity_m_s2"]
        rec["escape_velocity_km_s"] = feats["escape_velocity_km_s"]
        rec["hz_class"] = feats["hz_class"]
        rec["esi_score"] = feats["esi_score"]
        rec["feature_provenance"] = feats["feature_provenance"]
        enriched_rows.append(rec)

    ver = _dataset_version(ps_path)
    inserted = updated = 0
    if not dry_run:
        enriched_df = pd.DataFrame(enriched_rows)
        _write_processed_csv(enriched_df.drop(columns=["feature_provenance"], errors="ignore"), "catalog/exoplanets_clean.csv")
        inserted, updated = upsert_planets_batch(enriched_rows, source="NASA PSCompPars")

    metrics = {
        "run_id": f"catalog-ps-{uuid.uuid4().hex[:8]}",
        "pipeline_name": "catalog_pscomppars",
        "source_id": "nasa_pscomppars",
        "started_at": started,
        "finished_at": _now(),
        "duration_seconds": round(time.monotonic() - t0, 3),
        "status": "dry_run" if dry_run else "success",
        "records_extracted": len(raw_ps),
        "records_validated": val_res.rows_valid,
        "records_rejected": val_res.rows_quarantined,
        "records_inserted": inserted,
        "records_updated": updated,
        "dataset_version": ver,
        "checksum": sha256_file(ps_path),
    }
    if not dry_run:
        record_ingestion_run(metrics, val_res.to_dict())
    results["pscomppars"] = {**metrics, "started_at": started.isoformat(), "finished_at": metrics["finished_at"].isoformat(), "cleaning": clean_rep, "validation": val_res.to_dict()}

    # 2. STELLARHOSTS -> deduplicated stars table + processed CSV
    st_path = ROOT / sources["nasa_stellarhosts"]["local_snapshot"]
    started = _now()
    t0 = time.monotonic()
    raw_st = read_scientific_csv(st_path, comment="#")
    cleaned_st, st_clean_rep = clean_catalog_dataframe(
        raw_st, text_columns={"hostname", "sy_name", "st_spectype", "st_refname", "sy_refname"}
    )
    best_st = _pick_best_star_rows(cleaned_st)
    valid_st, _, st_val_res = validate_scientific_df(
        best_st, "stellarhosts", required_columns=["hostname"], primary_key_cols=["hostname"]
    )
    star_rows = valid_st.to_dict(orient="records")
    for sr in star_rows:
        sr["st_lum_solar"] = compute_stellar_luminosity_solar(sr.get("st_rad"), sr.get("st_teff"))

    st_ver = _dataset_version(st_path)
    st_ins = st_upd = 0
    if not dry_run:
        _write_processed_csv(pd.DataFrame(star_rows), "catalog/stellar_hosts_clean.csv")
        st_ins, st_upd = upsert_stars_batch(star_rows, source="NASA stellarhosts")

    st_metrics = {
        "run_id": f"catalog-st-{uuid.uuid4().hex[:8]}",
        "pipeline_name": "catalog_stellarhosts",
        "source_id": "nasa_stellarhosts",
        "started_at": started,
        "finished_at": _now(),
        "duration_seconds": round(time.monotonic() - t0, 3),
        "status": "dry_run" if dry_run else "success",
        "records_extracted": len(raw_st),
        "records_validated": st_val_res.rows_valid,
        "records_rejected": st_val_res.rows_quarantined,
        "records_inserted": st_ins,
        "records_updated": st_upd,
        "dataset_version": st_ver,
        "checksum": sha256_file(st_path),
    }
    if not dry_run:
        record_ingestion_run(st_metrics, st_val_res.to_dict())
    results["stellarhosts"] = {**st_metrics, "started_at": started.isoformat(), "finished_at": st_metrics["finished_at"].isoformat(), "cleaning": st_clean_rep, "validation": st_val_res.to_dict()}

    # 3. Entity resolution aliases (PSCompPars + Kepler + K2 + HWC + TOI)
    hwc_df = read_scientific_csv(ROOT / sources["phl_hwc"]["local_snapshot"], comment=None)
    toi_df = read_scientific_csv(ROOT / sources["nasa_tess_toi"]["local_snapshot"], comment="#")
    aliases = build_alias_records(
        pscomppars_df=valid_ps,
        kep_conf_path=ROOT / sources["nasa_kepler_conf_names"]["local_snapshot"],
        k2_conf_path=ROOT / sources["nasa_k2_conf_names"]["local_snapshot"],
        hwc_df=hwc_df,
        toi_df=toi_df,
    )
    a_ins = a_unch = 0
    if not dry_run:
        _write_processed_csv(pd.DataFrame(aliases), "catalog/object_aliases.csv")
        a_ins, a_unch = upsert_aliases_batch(aliases)
    results["object_aliases"] = {"total": len(aliases), "inserted": a_ins, "unchanged": a_unch}
    return results


def run_detection_module(registry: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    results: dict[str, Any] = {}
    sources = registry["sources"]

    # 1. TESS TOI -> tess_candidates table (unit-normalized ppm -> fraction retained alongside ppm!)
    toi_path = ROOT / sources["nasa_tess_toi"]["local_snapshot"]
    started = _now()
    t0 = time.monotonic()
    raw_toi = read_scientific_csv(toi_path, comment="#")
    cleaned_toi, toi_clean_rep = clean_catalog_dataframe(raw_toi, text_columns={"toi", "tid", "tfopwg_disp"})
    valid_toi, _, toi_val_res = validate_scientific_df(
        cleaned_toi, "tess_toi", required_columns=["toi", "tid"], primary_key_cols=["toi"]
    )
    toi_rows = valid_toi.to_dict(orient="records")
    for r in toi_rows:
        r["time_system"] = "BJD"
        r["transit_depth_fraction"] = trandep_ppm_to_fraction(r.get("pl_trandep"))
        teff = safe_float(r.get("st_teff")) or 5778.0
        r["esi_score"] = compute_esi(safe_float(r.get("pl_rade")), safe_float(r.get("pl_insol")), safe_float(r.get("pl_eqt")), None)
        r["hz_class"] = classify_hz(safe_float(r.get("pl_insol")), safe_float(r.get("pl_eqt")), teff)

    ins = upd = 0
    if not dry_run:
        _write_processed_csv(pd.DataFrame(toi_rows), "detection/tess_toi_clean.csv")
        ins, upd = upsert_tess_batch(toi_rows)
    metrics = {
        "run_id": f"det-toi-{uuid.uuid4().hex[:8]}",
        "pipeline_name": "detection_tess_toi",
        "source_id": "nasa_tess_toi",
        "started_at": started,
        "finished_at": _now(),
        "duration_seconds": round(time.monotonic() - t0, 3),
        "status": "dry_run" if dry_run else "success",
        "records_extracted": len(raw_toi),
        "records_validated": toi_val_res.rows_valid,
        "records_rejected": toi_val_res.rows_quarantined,
        "records_inserted": ins,
        "records_updated": upd,
        "dataset_version": _dataset_version(toi_path),
        "checksum": sha256_file(toi_path),
    }
    if not dry_run:
        record_ingestion_run(metrics, toi_val_res.to_dict())
    results["tess_toi"] = {**metrics, "started_at": started.isoformat(), "finished_at": metrics["finished_at"].isoformat(), "cleaning": toi_clean_rep}

    # 2. Microlensing processed benchmark catalog
    ml_path = ROOT / sources["nasa_microlensing"]["local_snapshot"]
    raw_ml = read_scientific_csv(ml_path, comment="#")
    cleaned_ml, ml_clean_rep = clean_catalog_dataframe(raw_ml, text_columns={"pl_name"})
    valid_ml, _, ml_val = validate_scientific_df(cleaned_ml, "microlensing", required_columns=["pl_name"], primary_key_cols=["pl_name"])
    if not dry_run:
        _write_processed_csv(valid_ml, "detection/microlensing_clean.csv")
    results["microlensing"] = {"rows_valid": len(valid_ml), "unique_planets": int(valid_ml["pl_name"].nunique()), "cleaning": ml_clean_rep}

    # 3. Direct imaging processed benchmark catalog
    di_path = ROOT / sources["nasa_direct_imaging"]["local_snapshot"]
    raw_di = read_scientific_csv(di_path, comment="#")
    cleaned_di, di_clean_rep = clean_catalog_dataframe(raw_di, text_columns={"plntname"})
    valid_di, _, di_val = validate_scientific_df(cleaned_di, "direct_imaging", required_columns=["plntname"], primary_key_cols=["plntname"])
    if not dry_run:
        _write_processed_csv(valid_di, "detection/direct_imaging_clean.csv")
    results["direct_imaging"] = {"rows_valid": len(valid_di), "unique_planets": int(valid_di["plntname"].nunique()), "cleaning": di_clean_rep}

    # 4. Kepler KOI cleaned snapshot (preserved with BKJD time system)
    koi_path = ROOT / sources["nasa_kepler_koi"]["local_snapshot"]
    raw_koi = read_scientific_csv(koi_path, comment="#")
    cleaned_koi, koi_clean_rep = clean_catalog_dataframe(raw_koi, text_columns={"kepoi_name", "kepler_name", "koi_disposition", "koi_pdisposition"})
    cleaned_koi["time_system"] = "BKJD"
    cleaned_koi["transit_depth_fraction"] = cleaned_koi["koi_depth"].map(trandep_ppm_to_fraction)
    valid_koi, _, koi_val = validate_scientific_df(
        cleaned_koi, "kepler_koi", required_columns=["kepid", "kepoi_name", "koi_disposition"], primary_key_cols=["kepoi_name"]
    )
    if not dry_run:
        _write_processed_csv(valid_koi, "detection/kepler_koi_clean.csv")
    results["kepler_koi"] = {"rows_valid": len(valid_koi), "cleaning": koi_clean_rep}
    return results


def run_habitability_module(registry: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    sources = registry["sources"]
    hwc_path = ROOT / sources["phl_hwc"]["local_snapshot"]
    started = _now()
    t0 = time.monotonic()
    raw_hwc = read_scientific_csv(hwc_path, comment=None)
    cleaned_hwc, clean_rep = clean_catalog_dataframe(
        raw_hwc, text_columns={"p_name", "s_name", "p_type", "p_type_temp", "s_type", "s_type_temp", "s_constellation"}
    )
    valid_hwc, _, val_res = validate_scientific_df(
        cleaned_hwc, "phl_hwc", required_columns=["p_name"], primary_key_cols=["p_name"]
    )
    if not dry_run:
        _write_processed_csv(valid_hwc, "habitability/hwc_clean.csv")

    hab_counts = valid_hwc["p_habitable"].value_counts(dropna=False).to_dict() if "p_habitable" in valid_hwc.columns else {}
    metrics = {
        "run_id": f"hab-hwc-{uuid.uuid4().hex[:8]}",
        "pipeline_name": "habitability_hwc",
        "source_id": "phl_hwc",
        "started_at": started,
        "finished_at": _now(),
        "duration_seconds": round(time.monotonic() - t0, 3),
        "status": "dry_run" if dry_run else "success",
        "records_extracted": len(raw_hwc),
        "records_validated": val_res.rows_valid,
        "records_rejected": val_res.rows_quarantined,
        "records_inserted": 0,
        "records_updated": 0,
        "dataset_version": _dataset_version(hwc_path),
        "checksum": sha256_file(hwc_path),
    }
    if not dry_run:
        record_ingestion_run(metrics, val_res.to_dict())
    return {
        **metrics,
        "started_at": started.isoformat(),
        "finished_at": metrics["finished_at"].isoformat(),
        "cleaning": clean_rep,
        "p_habitable_distribution": {str(k): int(v) for k, v in hab_counts.items()},
        "scientific_note": "P_HABITABLE is a PHL proxy label for physical suitability, NOT evidence of extraterrestrial life.",
    }


def _curated_molecular_reference_rows() -> list[dict[str, Any]]:
    """Curated, literature-cited molecular observations metadata (explicitly distinguishing evidence vs. life)."""
    return [
        {
            "planet_name": "WASP-39 b", "molecule": "CO2", "evidence_status": "published_detection",
            "abundance": None, "abundance_unit": None, "uncertainty": "26-sigma detection",
            "instrument": "JWST NIRSpec PRISM",
            "publication_doi": "10.1038/s41586-022-05269-w",
            "source_url": "https://doi.org/10.1038/s41586-022-05269-w",
            "interpretation": "First definitive CO2 atmospheric detection in an exoplanet.",
            "abiotic_alternatives": "Expected thermochemical product in metal-enriched hot Jupiter atmospheres.",
        },
        {
            "planet_name": "WASP-39 b", "molecule": "SO2", "evidence_status": "published_detection",
            "abundance": None, "abundance_unit": None, "uncertainty": "Strong photochemical feature (~4.05 um)",
            "instrument": "JWST NIRSpec G395H",
            "publication_doi": "10.1038/s41586-023-05902-2",
            "source_url": "https://doi.org/10.1038/s41586-023-05902-2",
            "interpretation": "Photochemically produced sulfur dioxide in a hot giant atmosphere.",
            "abiotic_alternatives": "Purely abiotic UV photochemistry.",
        },
        {
            "planet_name": "K2-18 b", "molecule": "CH4", "evidence_status": "published_detection",
            "abundance": None, "abundance_unit": "log10 volume mixing ratio", "uncertainty": "Published in Madhusudhan et al. 2023",
            "instrument": "JWST NIRISS/NIRSpec",
            "publication_doi": "10.3847/2041-8213/acf577",
            "source_url": "https://doi.org/10.3847/2041-8213/acf577",
            "interpretation": "Methane detected in a temperate sub-Neptune atmosphere.",
            "abiotic_alternatives": "Standard thermochemical/photochemical equilibrium in H2-rich sub-Neptunes.",
        },
        {
            "planet_name": "K2-18 b", "molecule": "CO2", "evidence_status": "published_detection",
            "abundance": None, "abundance_unit": "log10 volume mixing ratio", "uncertainty": "Published in Madhusudhan et al. 2023",
            "instrument": "JWST NIRISS/NIRSpec",
            "publication_doi": "10.3847/2041-8213/acf577",
            "source_url": "https://doi.org/10.3847/2041-8213/acf577",
            "interpretation": "Carbon dioxide detected alongside methane.",
            "abiotic_alternatives": "Abiotic carbon-bearing atmospheric chemistry.",
        },
        {
            "planet_name": "K2-18 b", "molecule": "DMS", "evidence_status": "conflicting_evidence",
            "abundance": None, "abundance_unit": None, "uncertainty": "Low-significance / debated follow-up",
            "instrument": "JWST NIRSpec/MIRI",
            "publication_doi": "10.3847/2041-8213/acf577",
            "source_url": "https://doi.org/10.3847/2041-8213/acf577",
            "interpretation": "Unconfirmed candidate signal; NOT accepted as biological evidence.",
            "abiotic_alternatives": "Spectral overlap with CH4/other hydrocarbons; abiotic synthesis pathways possible.",
        },
        {
            "planet_name": "TRAPPIST-1 b", "molecule": "CO2", "evidence_status": "not_detected",
            "abundance": None, "abundance_unit": None, "uncertainty": "Consistent with bare dark rock / thin atmosphere",
            "instrument": "JWST MIRI 15 um",
            "publication_doi": "10.1038/s41586-023-05951-7",
            "source_url": "https://doi.org/10.1038/s41586-023-05951-7",
            "interpretation": "Secondary eclipse brightness temperature rules out thick CO2-dominated atmosphere.",
            "abiotic_alternatives": "Atmospheric escape driven by M-dwarf stellar irradiation.",
        },
    ]


def run_biosignatures_module(registry: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    sources = registry["sources"]
    spec_path = ROOT / sources["nasa_atmospheres_spectra"]["local_snapshot"]
    started = _now()
    t0 = time.monotonic()
    raw_spec = read_scientific_csv(spec_path, comment=None)
    cleaned_spec, clean_rep = clean_catalog_dataframe(
        raw_spec, text_columns={"pl_name", "spec_type", "authors", "instrument", "facility", "note"}
    )
    valid_spec, _, val_res = validate_scientific_df(
        cleaned_spec, "atmospheric_spectra", required_columns=["pl_name", "spec_type"]
    )
    spec_rows: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for r in valid_spec.to_dict(orient="records"):
        raw_key = f"{r.get('pl_name')}|{r.get('spec_type')}|{r.get('instrument')}|{r.get('authors')}|{r.get('minwavelng')}|{r.get('maxwavelng')}"
        skey = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:24]
        if skey in seen_keys:
            continue
        seen_keys.add(skey)
        spec_rows.append(
            {
                "spectrum_key": skey,
                "planet_name": str(r["pl_name"]),
                "spec_type": str(r["spec_type"]),
                "authors": str(r["authors"]) if pd.notna(r.get("authors")) else None,
                "num_datapoints": safe_float(r.get("num_datapoints")),
                "instrument": str(r["instrument"]) if pd.notna(r.get("instrument")) else None,
                "facility": str(r["facility"]) if pd.notna(r.get("facility")) else None,
                "min_wavelength_um": safe_float(r.get("minwavelng")),
                "max_wavelength_um": safe_float(r.get("maxwavelng")),
                "min_tranmid_bjd": safe_float(r.get("mintranmid")),
                "max_tranmid_bjd": safe_float(r.get("maxtranmid")),
                "note": str(r["note"]) if pd.notna(r.get("note")) else None,
                "source": "NASA Exoplanet Archive Atmospheric Spectroscopy (local snapshot)",
            }
        )

    obs_path = ROOT / sources["nasa_jwst_obs_summary"]["local_snapshot"]
    raw_obs = read_scientific_csv(obs_path, comment=None)
    cleaned_obs, obs_clean_rep = clean_catalog_dataframe(raw_obs, text_columns={"pl_name", "hostname", "event", "status", "instrument", "facility"})
    mol_rows = _curated_molecular_reference_rows()

    s_ins = s_upd = m_ins = m_upd = 0
    if not dry_run:
        _write_processed_csv(pd.DataFrame(spec_rows), "biosignatures/atmospheric_spectra_clean.csv")
        _write_processed_csv(cleaned_obs, "biosignatures/jwst_observations_summary_clean.csv")
        s_ins, s_upd = upsert_spectra_batch(spec_rows)
        m_ins, m_upd = upsert_molecular_evidence(mol_rows)

    metrics = {
        "run_id": f"bio-spec-{uuid.uuid4().hex[:8]}",
        "pipeline_name": "biosignatures_spectra",
        "source_id": "nasa_atmospheres_spectra",
        "started_at": started,
        "finished_at": _now(),
        "duration_seconds": round(time.monotonic() - t0, 3),
        "status": "dry_run" if dry_run else "success",
        "records_extracted": len(raw_spec),
        "records_validated": len(spec_rows),
        "records_rejected": val_res.rows_quarantined,
        "records_inserted": s_ins,
        "records_updated": s_upd,
        "dataset_version": _dataset_version(spec_path),
        "checksum": sha256_file(spec_path),
    }
    if not dry_run:
        record_ingestion_run(metrics, val_res.to_dict())
    return {
        **metrics,
        "started_at": started.isoformat(),
        "finished_at": metrics["finished_at"].isoformat(),
        "spectra_cleaning": clean_rep,
        "jwst_obs_summary_rows": len(cleaned_obs),
        "molecular_evidence": {"total": len(mol_rows), "inserted": m_ins, "updated": m_upd},
    }


def _curated_image_asset_registry() -> list[dict[str, Any]]:
    """Initial image metadata registry distinguishing observations vs. artist concepts."""
    return [
        {
            "asset_id": "nasa_trappist1_concept",
            "object_name": "TRAPPIST-1",
            "object_type": "exoplanet_system",
            "title": "TRAPPIST-1 System Artist Concept",
            "description": "NASA/JPL-Caltech artist concept depicting the seven Earth-sized TRAPPIST-1 exoplanets.",
            "provider": "NASA JPL-Caltech",
            "source_page_url": "https://images.nasa.gov/details/PIA22098",
            "original_image_url": "https://images-assets.nasa.gov/image/PIA22098/PIA22098~orig.jpg",
            "thumbnail_url": "https://images-assets.nasa.gov/image/PIA22098/PIA22098~thumb.jpg",
            "mime_type": "image/jpeg",
            "credit": "NASA/JPL-Caltech",
            "license": "NASA Media Usage Guidelines (public domain)",
            "image_type": "artist_concept",
            "is_artist_concept": True,
        },
        {
            "asset_id": "nasa_jwst_wasp39b_spectrum",
            "object_name": "WASP-39 b",
            "object_type": "exoplanet",
            "title": "WASP-39 b Transmission Spectrum (JWST NIRSpec)",
            "description": "Scientific visualization of actual JWST NIRSpec transmission spectrum showing CO2 absorption at 4.3 um.",
            "provider": "NASA / ESA / CSA / STScI",
            "source_page_url": "https://esawebb.org/images/weic2212a/",
            "original_image_url": None,
            "thumbnail_url": None,
            "mime_type": "image/webp",
            "credit": "NASA, ESA, CSA, and L. Hustak (STScI)",
            "license": "ESA/Webb CC BY 4.0",
            "image_type": "scientific_visualization",
            "is_artist_concept": False,
        },
        {
            "asset_id": "nasa_earth_blue_marble",
            "object_name": "Earth",
            "object_type": "planet",
            "title": "Earth Blue Marble Observation",
            "description": "Composite satellite observation of Earth from NASA Visible Earth.",
            "provider": "NASA Visible Earth / GSFC",
            "source_page_url": "https://visibleearth.nasa.gov/",
            "original_image_url": "https://images-assets.nasa.gov/image/GSFC_20171208_Archive_e001435/GSFC_20171208_Archive_e001435~medium.jpg",
            "thumbnail_url": "https://images-assets.nasa.gov/image/GSFC_20171208_Archive_e001435/GSFC_20171208_Archive_e001435~thumb.jpg",
            "mime_type": "image/jpeg",
            "credit": "NASA/GSFC",
            "license": "NASA Media Usage Guidelines (public domain)",
            "image_type": "processed_observation",
            "is_artist_concept": False,
        },
    ]


def run_solar_system_module(registry: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    ref_path = ROOT / registry["sources"]["jpl_solar_system_reference"]["local_snapshot"]
    started = _now()
    t0 = time.monotonic()
    data = json.loads(ref_path.read_text(encoding="utf-8"))
    bodies = data["bodies"]
    snap_date = data["metadata"]["snapshot_date"]
    assets = _curated_image_asset_registry()

    b_ins = b_upd = img_ins = img_upd = 0
    if not dry_run:
        _write_processed_csv(pd.DataFrame(bodies), "solar_system/solar_system_bodies.csv")
        ASSETS_META_DIR.mkdir(parents=True, exist_ok=True)
        (ASSETS_META_DIR / "image_assets.json").write_text(json.dumps(assets, indent=2), encoding="utf-8")
        b_ins, b_upd = upsert_solar_system_bodies(bodies, snapshot_date=snap_date)
        img_ins, img_upd = upsert_image_assets(assets)

    metrics = {
        "run_id": f"solar-ref-{uuid.uuid4().hex[:8]}",
        "pipeline_name": "solar_system_reference",
        "source_id": "jpl_solar_system_reference",
        "started_at": started,
        "finished_at": _now(),
        "duration_seconds": round(time.monotonic() - t0, 3),
        "status": "dry_run" if dry_run else "success",
        "records_extracted": len(bodies),
        "records_validated": len(bodies),
        "records_rejected": 0,
        "records_inserted": b_ins,
        "records_updated": b_upd,
        "dataset_version": _dataset_version(ref_path),
        "checksum": sha256_file(ref_path),
    }
    if not dry_run:
        record_ingestion_run(metrics, {
            "dataset_name": "solar_system_bodies",
            "passed": True,
            "rows_total": len(bodies),
            "rows_valid": len(bodies),
            "rows_quarantined": 0,
            "rows_flagged": 0,
        })
    return {
        **metrics,
        "started_at": started.isoformat(),
        "finished_at": metrics["finished_at"].isoformat(),
        "image_assets": {"total": len(assets), "inserted": img_ins, "updated": img_upd},
    }


def run_pipeline(module: str = "all", dry_run: bool = False) -> dict[str, Any]:
    registry = load_source_registry()
    if not dry_run:
        sync_data_sources(registry)

    summary: dict[str, Any] = {
        "executed_at_utc": _now().isoformat(),
        "module": module,
        "dry_run": dry_run,
        "results": {},
    }
    mods = ["catalog", "detection", "habitability", "biosignatures", "solar-system"] if module == "all" else [module]
    for m in mods:
        if m == "catalog":
            summary["results"]["catalog"] = run_catalog_module(registry, dry_run=dry_run)
        elif m == "detection":
            summary["results"]["detection"] = run_detection_module(registry, dry_run=dry_run)
        elif m == "habitability":
            summary["results"]["habitability"] = run_habitability_module(registry, dry_run=dry_run)
        elif m == "biosignatures":
            summary["results"]["biosignatures"] = run_biosignatures_module(registry, dry_run=dry_run)
        elif m == "solar-system":
            summary["results"]["solar_system"] = run_solar_system_module(registry, dry_run=dry_run)
        else:
            raise ValueError(f"Unknown ETL module: {m}")
    return summary
