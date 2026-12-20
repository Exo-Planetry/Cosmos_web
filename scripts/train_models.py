"""Train scientifically justified baseline ML models with leakage-aware group splits.

Models trained (baseline only; deep learning research models remain untouched in 'research' status):
  1. Kepler KOI candidate classification: Logistic Regression, Random Forest, Gradient Boosting
  2. Habitability proxy classification (PHL HWC): Random Forest, Gradient Boosting
  3. Composite exoplanet catalog anomaly detection: 6-feature IsolationForest
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import GradientBoostingClassifier, IsolationForest, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
TRAINING = ROOT / "data" / "training"
MODELS_DIR = ROOT / "models"
CLASSICAL_DIR = MODELS_DIR / "classical_ml"
REGISTRY_PATH = MODELS_DIR / "registry.json"
EVAL_DIR = ROOT / "reports" / "ml_evaluation"
SEED = 42


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _eval_binary(model: Pipeline, X: pd.DataFrame, y: np.ndarray) -> dict[str, Any]:
    pred = model.predict(X)
    proba = model.predict_proba(X)[:, 1]
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    fpr = fp / max(fp + tn, 1)
    fnr = fn / max(fn + tp, 1)
    return {
        "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y, pred, zero_division=0)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y, pred)), 4),
        "roc_auc": round(float(roc_auc_score(y, proba)), 4),
        "pr_auc": round(float(average_precision_score(y, proba)), 4),
        "false_positive_rate": round(float(fpr), 4),
        "false_negative_rate": round(float(fnr), 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def train_kepler_baselines() -> list[dict[str, Any]]:
    ds_dir = TRAINING / "kepler_koi_v1"
    manifest = json.loads((ds_dir / "manifest.json").read_text(encoding="utf-8"))
    feats = manifest["feature_columns"]
    tr = pd.read_csv(ds_dir / "train.csv")
    va = pd.read_csv(ds_dir / "val.csv")
    te = pd.read_csv(ds_dir / "test.csv")

    X_tr, y_tr = tr[feats], tr["target"].to_numpy()
    X_va, y_va = va[feats], va["target"].to_numpy()
    X_te, y_te = te[feats], te["target"].to_numpy()

    candidates = [
        (
            "kepler-koi-logistic-regression",
            "LogisticRegression",
            Pipeline([
                ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED)),
            ]),
        ),
        (
            "kepler-koi-random-forest",
            "RandomForestClassifier",
            Pipeline([
                ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
                ("clf", RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=SEED, n_jobs=-1)),
            ]),
        ),
        (
            "kepler-koi-gradient-boosting",
            "GradientBoostingClassifier",
            Pipeline([
                ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
                ("clf", GradientBoostingClassifier(random_state=SEED)),
            ]),
        ),
    ]

    CLASSICAL_DIR.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []
    for name, arch, pipe in candidates:
        pipe.fit(X_tr, y_tr)
        val_m = _eval_binary(pipe, X_va, y_va)
        test_m = _eval_binary(pipe, X_te, y_te)
        art_path = CLASSICAL_DIR / f"{name}_v1.joblib"
        joblib.dump(pipe, art_path)
        entries.append({
            "model_id": f"{name}-v1",
            "name": name,
            "version": "1.0.0",
            "kind": "candidate-classification",
            "architecture": arch,
            "training_dataset_version": manifest["dataset_id"],
            "feature_schema_version": "kepler_koi_features_v1",
            "training_date": datetime.now(timezone.utc).isoformat(),
            "validation_metrics": val_m,
            "test_metrics": test_m,
            "metrics": test_m,
            "artifact_path": str(art_path.relative_to(ROOT).as_posix()),
            "artifact_checksum": _sha256(art_path),
            "dependency_versions": {"sklearn": sklearn.__version__, "numpy": np.__version__},
            "random_seed": SEED,
            "scientific_assumptions": "Trained on Kepler DR25 KOI CONFIRMED vs FALSE POSITIVE only; grouped by kepid; disposition/fpflag leakage columns excluded.",
            "limitations": "Catalog-level vetting baseline only; does not replace light-curve vetting, centroid analysis, or follow-up spectroscopy.",
            "approval_status": "validated",
            "status": "validated",
        })
    return entries


def train_habitability_proxy_baselines() -> list[dict[str, Any]]:
    ds_dir = TRAINING / "habitability_proxy_v1"
    manifest = json.loads((ds_dir / "manifest.json").read_text(encoding="utf-8"))
    feats = manifest["feature_columns"]
    tr = pd.read_csv(ds_dir / "train.csv")
    va = pd.read_csv(ds_dir / "val.csv")
    te = pd.read_csv(ds_dir / "test.csv")

    X_tr, y_tr = tr[feats], tr["target"].to_numpy()
    X_va, y_va = va[feats], va["target"].to_numpy()
    X_te, y_te = te[feats], te["target"].to_numpy()

    candidates = [
        (
            "hwc-habitability-proxy-rf",
            "RandomForestClassifier",
            Pipeline([
                ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
                ("clf", RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=SEED, n_jobs=-1)),
            ]),
        ),
        (
            "hwc-habitability-proxy-gb",
            "GradientBoostingClassifier",
            Pipeline([
                ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
                ("clf", GradientBoostingClassifier(random_state=SEED)),
            ]),
        ),
    ]

    entries: list[dict[str, Any]] = []
    for name, arch, pipe in candidates:
        pipe.fit(X_tr, y_tr)
        val_m = _eval_binary(pipe, X_va, y_va)
        test_m = _eval_binary(pipe, X_te, y_te)
        art_path = CLASSICAL_DIR / f"{name}_v1.joblib"
        joblib.dump(pipe, art_path)
        entries.append({
            "model_id": f"{name}-v1",
            "name": name,
            "version": "1.0.0",
            "kind": "habitability-proxy-classification",
            "architecture": arch,
            "training_dataset_version": manifest["dataset_id"],
            "feature_schema_version": "hwc_proxy_features_v1",
            "training_date": datetime.now(timezone.utc).isoformat(),
            "validation_metrics": val_m,
            "test_metrics": test_m,
            "metrics": test_m,
            "artifact_path": str(art_path.relative_to(ROOT).as_posix()),
            "artifact_checksum": _sha256(art_path),
            "dependency_versions": {"sklearn": sklearn.__version__, "numpy": np.__version__},
            "random_seed": SEED,
            "scientific_assumptions": "Proxy classifier predicting PHL HWC P_HABITABLE > 0 from planetary/stellar parameters grouped by host star.",
            "limitations": "SEVERE class imbalance (~1.25% positives). Physical suitability proxy ONLY — NEVER a probability of extraterrestrial life.",
            "approval_status": "validated",
            "status": "validated",
        })
    return entries


def train_anomaly_detector() -> dict[str, Any]:
    ds_dir = TRAINING / "anomaly_catalog_v1"
    manifest = json.loads((ds_dir / "manifest.json").read_text(encoding="utf-8"))
    feats = manifest["feature_columns"]
    df = pd.read_csv(ds_dir / "catalog_features.csv")
    X_full = df[feats].copy()
    complete_mask = X_full.notna().all(axis=1)
    X = X_full.loc[complete_mask].to_numpy(dtype=float)

    pipe = Pipeline([
        ("scaler", StandardScaler()),
        ("iso", IsolationForest(n_estimators=250, contamination="auto", random_state=SEED)),
    ])
    pipe.fit(X)
    preds = pipe.predict(X)
    scores = pipe.decision_function(X)
    anom_frac = float((preds == -1).mean())

    art_path = CLASSICAL_DIR / "catalog_isolation_forest_v2.joblib"
    joblib.dump({"pipeline": pipe, "features": feats}, art_path)

    return {
        "model_id": "catalog-anomaly-isolation-forest-v2",
        "name": "catalog-anomaly-isolation-forest",
        "version": "2.0.0",
        "kind": "anomaly-detection",
        "architecture": "StandardScaler+IsolationForest",
        "training_dataset_version": manifest["dataset_id"],
        "feature_schema_version": "anomaly_6feat_v2",
        "training_date": datetime.now(timezone.utc).isoformat(),
        "validation_metrics": {
            "complete_cases_fitted": int(len(X)),
            "flagged_anomalous_count": int((preds == -1).sum()),
            "flagged_anomalous_fraction": round(anom_frac, 4),
            "decision_score_min": round(float(scores.min()), 4),
            "decision_score_median": round(float(np.median(scores)), 4),
            "decision_score_max": round(float(scores.max()), 4),
        },
        "test_metrics": {},
        "metrics": {"complete_cases_fitted": int(len(X)), "flagged_anomalous_fraction": round(anom_frac, 4)},
        "artifact_path": str(art_path.relative_to(ROOT).as_posix()),
        "artifact_checksum": _sha256(art_path),
        "dependency_versions": {"sklearn": sklearn.__version__, "numpy": np.__version__},
        "random_seed": SEED,
        "scientific_assumptions": "Unsupervised outlier detection across 6 physical/orbital features (pl_rade, pl_bmasse, pl_orbper, pl_eqt, pl_insol, st_teff).",
        "limitations": "Anomalous status means statistically unusual in catalog parameter space, NOT erroneous and NOT habitable/confirmed.",
        "approval_status": "approved",
        "status": "approved",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Train baseline ML models.")
    parser.add_argument("--model", choices=["baseline", "kepler", "habitability", "anomaly"], default="baseline")
    args = parser.parse_args()

    trained: list[dict[str, Any]] = []
    if args.model in ("baseline", "kepler"):
        trained.extend(train_kepler_baselines())
    if args.model in ("baseline", "habitability"):
        trained.extend(train_habitability_proxy_baselines())
    if args.model in ("baseline", "anomaly"):
        trained.append(train_anomaly_detector())

    # Preserve existing research-only PyTorch architectures honestly
    research_entries = [
        {"name": "transit-cnn-transformer", "version": "0.1.0", "kind": "time-series", "status": "research", "approval_status": "research", "metrics": {}, "limitations": "Untrained research architecture; requires labeled FITS light curves."},
        {"name": "spectral-autoencoder", "version": "0.1.0", "kind": "representation-learning", "status": "research", "approval_status": "research", "metrics": {}, "limitations": "Untrained research architecture; requires full spectral flux arrays."},
        {"name": "multimodal-assessor", "version": "0.1.0", "kind": "multimodal", "status": "research", "approval_status": "research", "metrics": {}, "limitations": "Untrained experimental fusion model."},
        {"name": "physics-informed-network", "version": "0.1.0", "kind": "physics-informed", "status": "research", "approval_status": "research", "metrics": {}, "limitations": "Untrained physics-informed objective prototype."},
    ]
    registry = research_entries + trained
    REGISTRY_PATH.write_text(json.dumps(registry, indent=2), encoding="utf-8")

    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    eval_path = EVAL_DIR / "baseline_metrics.json"
    eval_path.write_text(json.dumps({"generated_at_utc": datetime.now(timezone.utc).isoformat(), "models": trained}, indent=2), encoding="utf-8")

    print(f"Trained {len(trained)} baseline models. Registry updated: models/registry.json")
    for m in trained:
        tm = m.get("test_metrics") or m.get("validation_metrics") or {}
        print(f"  {m['name']} v{m['version']} ({m['status']}): {tm}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
