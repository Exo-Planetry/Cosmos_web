"""Prepare versioned, leakage-aware, group-split ML datasets from processed catalogs.

Datasets prepared:
  1. data/training/kepler_koi_v1/           (CONFIRMED vs FALSE POSITIVE; grouped by kepid; NO leakage columns)
  2. data/training/habitability_proxy_v1/   (PHL HWC P_HABITABLE > 0 proxy; grouped by host star)
  3. data/training/anomaly_catalog_v1/      (Multi-feature composite catalog matrix for IsolationForest)
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
TRAINING = ROOT / "data" / "training"
SEED = 42

# Strictly non-leaking observational/physical features for Kepler KOI binary classification
KOI_FEATURES = [
    "koi_period",
    "koi_duration",
    "koi_depth",
    "koi_impact",
    "koi_prad",
    "koi_teq",
    "koi_insol",
    "koi_model_snr",
    "koi_steff",
    "koi_slogg",
    "koi_srad",
]
# Explicitly excluded to prevent target leakage:
KOI_EXCLUDED_LEAKAGE_COLS = [
    "koi_disposition",
    "koi_pdisposition",
    "koi_score",
    "koi_fpflag_nt",
    "koi_fpflag_ss",
    "koi_fpflag_co",
    "koi_fpflag_ec",
    "kepler_name",
]

HAB_FEATURES = [
    "p_mass",
    "p_radius",
    "p_period",
    "p_semi_major_axis",
    "p_eccentricity",
    "p_flux",
    "p_temp_equil",
    "s_temperature",
    "s_radius",
    "s_mass",
    "s_luminosity",
    "s_metallicity",
]

ANOMALY_FEATURES = [
    "pl_rade",
    "pl_bmasse",
    "pl_orbper",
    "pl_eqt",
    "pl_insol",
    "st_teff",
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _group_split_70_15_15(df: pd.DataFrame, group_col: str, seed: int = SEED) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    gss1 = GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=seed)
    train_idx, temp_idx = next(gss1.split(df, groups=df[group_col]))
    train_df = df.iloc[train_idx].reset_index(drop=True)
    temp_df = df.iloc[temp_idx].reset_index(drop=True)

    gss2 = GroupShuffleSplit(n_splits=1, test_size=0.50, random_state=seed)
    val_idx, test_idx = next(gss2.split(temp_df, groups=temp_df[group_col]))
    val_df = temp_df.iloc[val_idx].reset_index(drop=True)
    test_df = temp_df.iloc[test_idx].reset_index(drop=True)

    # Assert zero group leakage across splits
    g_tr, g_va, g_te = set(train_df[group_col]), set(val_df[group_col]), set(test_df[group_col])
    assert not (g_tr & g_va), "Group leakage between train and val!"
    assert not (g_tr & g_te), "Group leakage between train and test!"
    assert not (g_va & g_te), "Group leakage between val and test!"
    return train_df, val_df, test_df


def prepare_kepler_koi() -> dict[str, Any]:
    src = PROCESSED / "detection" / "kepler_koi_clean.csv"
    df = pd.read_csv(src, low_memory=False)
    out_dir = TRAINING / "kepler_koi_v1"
    out_dir.mkdir(parents=True, exist_ok=True)

    candidates = df[df["koi_disposition"] == "CANDIDATE"].copy()
    labeled = df[df["koi_disposition"].isin(["CONFIRMED", "FALSE POSITIVE"])].copy()
    labeled["target"] = (labeled["koi_disposition"] == "CONFIRMED").astype(int)
    keep_cols = ["kepid", "kepoi_name", "target"] + [c for c in KOI_FEATURES if c in labeled.columns]
    labeled = labeled[keep_cols].copy()
    for c in KOI_FEATURES:
        if c in labeled.columns:
            labeled[c] = pd.to_numeric(labeled[c], errors="coerce")

    train_df, val_df, test_df = _group_split_70_15_15(labeled, group_col="kepid", seed=SEED)
    train_df.to_csv(out_dir / "train.csv", index=False)
    val_df.to_csv(out_dir / "val.csv", index=False)
    test_df.to_csv(out_dir / "test.csv", index=False)
    candidates[["kepid", "kepoi_name"] + [c for c in KOI_FEATURES if c in candidates.columns]].to_csv(
        out_dir / "unresolved_candidates.csv", index=False
    )

    manifest = {
        "dataset_id": "kepler_koi_v1",
        "source_file": str(src.relative_to(ROOT).as_posix()),
        "source_sha256": _sha256(src),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_seed": SEED,
        "group_column": "kepid",
        "leakage_verified_zero_group_overlap": True,
        "excluded_leakage_columns": KOI_EXCLUDED_LEAKAGE_COLS,
        "feature_columns": [c for c in KOI_FEATURES if c in labeled.columns],
        "target_definition": "1 = CONFIRMED, 0 = FALSE POSITIVE (unresolved CANDIDATE excluded from supervised splits)",
        "splits": {
            "train": {"rows": len(train_df), "positive_rate": round(float(train_df["target"].mean()), 4)},
            "val": {"rows": len(val_df), "positive_rate": round(float(val_df["target"].mean()), 4)},
            "test": {"rows": len(test_df), "positive_rate": round(float(test_df["target"].mean()), 4)},
            "unresolved_candidates": {"rows": len(candidates)},
        },
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def prepare_habitability_proxy() -> dict[str, Any]:
    src = PROCESSED / "habitability" / "hwc_clean.csv"
    df = pd.read_csv(src, low_memory=False)
    out_dir = TRAINING / "habitability_proxy_v1"
    out_dir.mkdir(parents=True, exist_ok=True)

    df = df.dropna(subset=["p_habitable", "s_name"]).copy()
    df["target"] = (pd.to_numeric(df["p_habitable"], errors="coerce").fillna(0) > 0).astype(int)
    feats = [c for c in HAB_FEATURES if c in df.columns]
    clean = df[["p_name", "s_name", "target"] + feats].copy()
    for c in feats:
        clean[c] = pd.to_numeric(clean[c], errors="coerce")

    train_df, val_df, test_df = _group_split_70_15_15(clean, group_col="s_name", seed=SEED)
    train_df.to_csv(out_dir / "train.csv", index=False)
    val_df.to_csv(out_dir / "val.csv", index=False)
    test_df.to_csv(out_dir / "test.csv", index=False)

    manifest = {
        "dataset_id": "habitability_proxy_v1",
        "source_file": str(src.relative_to(ROOT).as_posix()),
        "source_sha256": _sha256(src),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_seed": SEED,
        "group_column": "s_name",
        "leakage_verified_zero_group_overlap": True,
        "excluded_leakage_columns": ["p_habitable", "p_habzone_con", "p_habzone_opt", "p_esi", "p_type_temp", "p_temp_surf"],
        "feature_columns": feats,
        "target_definition": "1 = PHL HWC P_HABITABLE in {1, 2} (physical suitability proxy), 0 = P_HABITABLE == 0. NOT a probability of life.",
        "splits": {
            "train": {"rows": len(train_df), "positives": int(train_df["target"].sum())},
            "val": {"rows": len(val_df), "positives": int(val_df["target"].sum())},
            "test": {"rows": len(test_df), "positives": int(test_df["target"].sum())},
        },
        "class_imbalance_warning": "Severe positive class scarcity (~1.25% positives); evaluate primarily with PR-AUC, Recall, Balanced Accuracy, and F1.",
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def prepare_anomaly_catalog() -> dict[str, Any]:
    src = PROCESSED / "catalog" / "exoplanets_clean.csv"
    df = pd.read_csv(src, low_memory=False)
    out_dir = TRAINING / "anomaly_catalog_v1"
    out_dir.mkdir(parents=True, exist_ok=True)

    feats = [c for c in ANOMALY_FEATURES if c in df.columns]
    mat = df[["pl_name", "hostname"] + feats].copy()
    for c in feats:
        mat[c] = pd.to_numeric(mat[c], errors="coerce")
    mat.to_csv(out_dir / "catalog_features.csv", index=False)

    manifest = {
        "dataset_id": "anomaly_catalog_v1",
        "source_file": str(src.relative_to(ROOT).as_posix()),
        "source_sha256": _sha256(src),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "feature_columns": feats,
        "rows": int(len(mat)),
        "complete_cases": int(mat[feats].dropna().shape[0]),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    m1 = prepare_kepler_koi()
    m2 = prepare_habitability_proxy()
    m3 = prepare_anomaly_catalog()
    print(json.dumps({"kepler_koi_v1": m1["splits"], "habitability_proxy_v1": m2["splits"], "anomaly_catalog_v1": {"rows": m3["rows"], "complete_cases": m3["complete_cases"]}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
