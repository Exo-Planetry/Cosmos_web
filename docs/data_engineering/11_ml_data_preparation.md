# 11 — Machine Learning Data Preparation & Evaluation

## Dataset Versioning & Leakage Controls

All supervised datasets use `GroupShuffleSplit` (70% train / 15% validation / 15% test, `seed=42`) with explicit assertions verifying **zero host-star overlap** across splits.

```mermaid
flowchart LR
    P["Processed Catalogs\n(data/processed/)"] --> S["prepare_ml_data.py\n(Leakage check + GroupShuffleSplit)"]
    S --> D1["kepler_koi_v1\n(group: kepid)"]
    S --> D2["habitability_proxy_v1\n(group: s_name)"]
    S --> D3["anomaly_catalog_v1\n(6 physical features)"]
    D1 --> T["train_models.py\n(train-only Imputer+Scaler)"]
    D2 --> T
    D3 --> T
    T --> R["models/registry.json\n& reports/ml_evaluation/"]
```

### Excluded Leakage Columns (`kepler_koi_v1`)
`koi_disposition`, `koi_pdisposition`, `koi_score`, `koi_fpflag_nt`, `koi_fpflag_ss`, `koi_fpflag_co`, `koi_fpflag_ec`, `kepler_name`. Unresolved `CANDIDATE` rows (1,977) are stored separately in `unresolved_candidates.csv`.

## Measured Held-Out Test Metrics (`reports/ml_evaluation/baseline_metrics.json`)

| Model | Version | Status | Precision | Recall | F1 | Balanced Acc | ROC-AUC | PR-AUC | FPR | FNR |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `kepler-koi-logistic-regression` | 1.0.0 | `validated` | 0.7368 | 0.8943 | 0.8080 | 0.8446 | 0.9128 | 0.8254 | 0.2051 | 0.1057 |
| `kepler-koi-random-forest` | 1.0.0 | `validated` | 0.8908 | 0.8987 | 0.8947 | 0.9140 | 0.9719 | 0.9511 | 0.0707 | 0.1013 |
| `kepler-koi-gradient-boosting` | 1.0.0 | `validated` | 0.9056 | 0.8877 | 0.8966 | 0.9141 | 0.9722 | 0.9509 | 0.0594 | 0.1123 |
| `hwc-habitability-proxy-rf` | 1.0.0 | `validated` | 1.0000 | 0.8571 | 0.9231 | 0.9286 | 0.9998 | 0.9901 | 0.0000 | 0.1429 |
| `hwc-habitability-proxy-gb` | 1.0.0 | `validated` | 1.0000 | 0.8571 | 0.9231 | 0.9286 | 0.9999 | 0.9952 | 0.0000 | 0.1429 |

### Anomaly Detection Baseline
- `catalog-anomaly-isolation-forest` v2.0.0 (`approved`): Fitted on **5,755** complete 6-feature vectors (`pl_rade`, `pl_bmasse`, `pl_orbper`, `pl_eqt`, `pl_insol`, `st_teff`). Flags **551** (`9.57%`) statistically unusual objects. Artifact saved at `models/classical_ml/catalog_isolation_forest_v2.joblib`.

### Research-Only Models (NOT Validated)
- `transit-cnn-transformer` v0.1.0 — `research` (no labeled FITS light-curve training run performed)
- `spectral-autoencoder` v0.1.0 — `research` (requires full spectral flux arrays)
- `multimodal-assessor` v0.1.0 — `research` (experimental)
- `physics-informed-network` v0.1.0 — `research` (experimental)

## Important Scientific Caveat on HWC Proxy Models
The high ROC-AUC / PR-AUC on `hwc-habitability-proxy-*` reflects the fact that PHL's `P_HABITABLE` label is derived directly from physical parameter thresholds (radius, mass, flux, equilibrium temperature). These models approximate PHL's heuristic classification boundary under severe class imbalance (14 positives in 838 test rows) and **must never** be presented as predicting the existence of extraterrestrial life.
