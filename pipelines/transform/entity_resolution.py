"""Authoritative cross-catalog entity resolution and canonical alias builder."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

from pipelines.transform.cleaning import read_scientific_csv


def normalize_object_key(name: str) -> str:
    """Create a deterministic lookup key preserving alphanumeric identity."""
    return re.sub(r"[^a-z0-9]+", "", str(name).strip().lower())


def build_alias_records(
    pscomppars_df: pd.DataFrame | None = None,
    kep_conf_path: Path | None = None,
    k2_conf_path: Path | None = None,
    hwc_df: pd.DataFrame | None = None,
    toi_df: pd.DataFrame | None = None,
) -> list[dict[str, Any]]:
    """Build deduplicated authoritative alias rows mapping external IDs to canonical object names."""
    seen: set[tuple[str, str, str]] = set()
    aliases: list[dict[str, Any]] = []

    def _add(canonical_name: Any, entity_type: str, id_system: str, external_id: Any, source: str) -> None:
        if pd.isna(canonical_name) or pd.isna(external_id):
            return
        cn = str(canonical_name).strip()
        eid = str(external_id).strip()
        if not cn or not eid or eid.lower() in ("nan", "none"):
            return
        key = (entity_type, id_system, eid)
        if key in seen:
            return
        seen.add(key)
        aliases.append(
            {
                "canonical_name": cn,
                "canonical_key": normalize_object_key(cn),
                "entity_type": entity_type,
                "id_system": id_system,
                "external_id": eid,
                "source": source,
            }
        )

    if pscomppars_df is not None:
        for _, r in pscomppars_df.iterrows():
            pl = r.get("pl_name")
            host = r.get("hostname")
            _add(pl, "planet", "nasa_pl_name", pl, "nasa_pscomppars")
            _add(host, "star", "nasa_hostname", host, "nasa_pscomppars")

    if kep_conf_path and kep_conf_path.exists():
        kdf = read_scientific_csv(kep_conf_path, comment="#")
        for _, r in kdf.iterrows():
            pl = r.get("pl_name")
            _add(pl, "planet", "kepler_name", r.get("kepler_name"), "nasa_kep_conf_names")
            _add(pl, "planet", "koi_name", r.get("koi_name"), "nasa_kep_conf_names")
            if pd.notna(r.get("kepid")):
                try:
                    kic_val = f"KIC {int(float(r['kepid']))}"
                    _add(pl, "planet", "kic", kic_val, "nasa_kep_conf_names")
                except (ValueError, TypeError):
                    pass

    if k2_conf_path and k2_conf_path.exists():
        k2df = read_scientific_csv(k2_conf_path, comment="#")
        for _, r in k2df.iterrows():
            pl = r.get("pl_name")
            _add(pl, "planet", "k2_name", r.get("k2_name"), "nasa_k2_conf_names")
            if pd.notna(r.get("epic_id")):
                try:
                    epic_val = f"EPIC {int(float(r['epic_id']))}"
                    _add(pl, "planet", "epic", epic_val, "nasa_k2_conf_names")
                except (ValueError, TypeError):
                    pass

    if hwc_df is not None:
        for _, r in hwc_df.iterrows():
            pl = r.get("p_name") or r.get("P_NAME")
            host = r.get("s_name") or r.get("S_NAME")
            _add(pl, "planet", "phl_hwc", pl, "phl_hwc")
            hd = r.get("s_name_hd") or r.get("S_NAME_HD")
            hip = r.get("s_name_hip") or r.get("S_NAME_HIP")
            _add(host, "star", "hd", hd, "phl_hwc")
            _add(host, "star", "hip", hip, "phl_hwc")

    if toi_df is not None:
        for _, r in toi_df.iterrows():
            toi_val = r.get("toi")
            tid_val = r.get("tid")
            if pd.notna(toi_val):
                toi_name = f"TOI-{toi_val}"
                _add(toi_name, "candidate", "tess_toi", toi_name, "nasa_tess_toi")
                if pd.notna(tid_val):
                    try:
                        tic_str = f"TIC {int(float(tid_val))}"
                        _add(toi_name, "candidate", "tic", tic_str, "nasa_tess_toi")
                    except (ValueError, TypeError):
                        pass

    return aliases
