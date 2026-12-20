"""Context-aware scientific schema and plausibility validator with quarantine routing."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

QUARANTINE_DIR = Path(__file__).resolve().parents[2] / "data" / "quarantine"


@dataclass
class ValidationResult:
    dataset_name: str
    passed: bool
    rows_total: int
    rows_valid: int
    rows_quarantined: int
    rows_flagged: int
    schema_errors: list[str] = field(default_factory=list)
    quality_checks: dict[str, Any] = field(default_factory=dict)
    quarantine_path: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset_name": self.dataset_name,
            "passed": self.passed,
            "rows_total": self.rows_total,
            "rows_valid": self.rows_valid,
            "rows_quarantined": self.rows_quarantined,
            "rows_flagged": self.rows_flagged,
            "schema_errors": self.schema_errors,
            "quality_checks": self.quality_checks,
            "quarantine_path": self.quarantine_path,
            "validated_at_utc": datetime.now(timezone.utc).isoformat(),
        }


def validate_scientific_df(
    df: pd.DataFrame,
    dataset_name: str,
    required_columns: list[str],
    primary_key_cols: list[str] | None = None,
    save_quarantine: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame, ValidationResult]:
    """Validate schema and physics bounds.

    Crucially, astronomical quantities that can validly be negative (radial velocity,
    metallicity [Fe/H], parallax noise, signed retrograde rotation periods) are NOT rejected.
    Only unphysical/corrupt records (missing PK, negative radius/mass/temp/distance, RA/Dec
    outside sky coordinates) are quarantined or flagged.
    """
    schema_errors = [c for c in required_columns if c not in df.columns]
    if schema_errors:
        res = ValidationResult(
            dataset_name=dataset_name,
            passed=False,
            rows_total=len(df),
            rows_valid=0,
            rows_quarantined=len(df),
            rows_flagged=0,
            schema_errors=[f"Missing required column: {c}" for c in schema_errors],
        )
        return df.iloc[0:0].copy(), df.copy(), res

    quarantine_mask = pd.Series(False, index=df.index)
    quarantine_reasons: dict[int, list[str]] = {}
    flag_counts: dict[str, int] = {}

    def _add_quarantine(mask: pd.Series, reason: str) -> None:
        nonlocal quarantine_mask
        hit = mask.fillna(False)
        cnt = int(hit.sum())
        if cnt:
            quarantine_mask = quarantine_mask | hit
            flag_counts[f"quarantine:{reason}"] = cnt
            for idx in df.index[hit]:
                quarantine_reasons.setdefault(idx, []).append(reason)

    def _record_flag(mask: pd.Series, name: str) -> None:
        cnt = int(mask.fillna(False).sum())
        if cnt:
            flag_counts[f"flag:{name}"] = cnt

    # Primary key non-null check
    for pk in primary_key_cols or []:
        if pk in df.columns:
            null_pk = df[pk].isna() | (df[pk].astype(str).str.strip() == "")
            _add_quarantine(null_pk, f"missing_primary_key_{pk}")

    # Strictly positive physical quantities (when present)
    positive_checks = [
        ("pl_rade", "non_positive_radius_earth"),
        ("radius_earth", "non_positive_radius_earth"),
        ("pl_bmasse", "non_positive_mass_earth"),
        ("pl_masse", "non_positive_mass_earth"),
        ("pl_orbper", "non_positive_orbital_period"),
        ("koi_period", "non_positive_koi_period"),
        ("koi_prad", "non_positive_koi_radius"),
        ("st_teff", "non_positive_stellar_teff"),
        ("st_rad", "non_positive_stellar_radius"),
        ("st_mass", "non_positive_stellar_mass"),
        ("pl_eqt", "non_positive_equilibrium_temp"),
        ("sy_dist", "non_positive_distance_pc"),
    ]
    for col, label in positive_checks:
        if col in df.columns:
            s = pd.to_numeric(df[col], errors="coerce")
            bad = s.notna() & (s <= 0)
            _record_flag(bad, label)
            # Only quarantine impossible negative planet/star radius or period <= 0
            if col in ("pl_rade", "pl_orbper", "st_teff"):
                _add_quarantine(s.notna() & (s < 0), f"negative_{col}")

    # Coordinate range checks
    if "ra" in df.columns:
        ra = pd.to_numeric(df["ra"], errors="coerce")
        _add_quarantine(ra.notna() & ((ra < 0) | (ra > 360)), "ra_out_of_range_0_360")
    if "dec" in df.columns:
        dec = pd.to_numeric(df["dec"], errors="coerce")
        _add_quarantine(dec.notna() & ((dec < -90) | (dec > 90)), "dec_out_of_range_m90_90")

    # Orbital eccentricity flagged (not deleted — parabolic/hyperbolic or noisy solutions may exist)
    for ecc_col in ("pl_orbeccen", "p_eccentricity"):
        if ecc_col in df.columns:
            ecc = pd.to_numeric(df[ecc_col], errors="coerce")
            _record_flag(ecc.notna() & ((ecc < 0) | (ecc >= 1.0)), f"{ecc_col}_outside_bound_orbit")

    # Scientific plausibility flags (retained for research, NEVER deleted!)
    if "pl_insol" in df.columns:
        insol = pd.to_numeric(df["pl_insol"], errors="coerce")
        _record_flag(insol.notna() & (insol < 0), "negative_stellar_flux")
        _record_flag(insol.notna() & (insol > 1e5), "extreme_stellar_flux_gt_1e5")

    valid_df = df.loc[~quarantine_mask].copy().reset_index(drop=True)
    quarantine_df = df.loc[quarantine_mask].copy()
    if len(quarantine_df) > 0:
        quarantine_df["_quarantine_reasons"] = [
            ";".join(quarantine_reasons.get(idx, [])) for idx in quarantine_df.index
        ]
        quarantine_df = quarantine_df.reset_index(drop=True)

    q_path_str: str | None = None
    if save_quarantine and len(quarantine_df) > 0:
        QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
        q_path = QUARANTINE_DIR / f"{dataset_name}_quarantine.csv"
        quarantine_df.to_csv(q_path, index=False)
        q_path_str = str(q_path)

    total_flagged = sum(v for k, v in flag_counts.items() if k.startswith("flag:"))
    res = ValidationResult(
        dataset_name=dataset_name,
        passed=True,
        rows_total=int(len(df)),
        rows_valid=int(len(valid_df)),
        rows_quarantined=int(len(quarantine_df)),
        rows_flagged=int(total_flagged),
        schema_errors=[],
        quality_checks=flag_counts,
        quarantine_path=q_path_str,
    )
    return valid_df, quarantine_df, res
