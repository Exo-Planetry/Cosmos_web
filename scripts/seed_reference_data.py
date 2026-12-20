"""Idempotently seed controlled-vocabulary reference tables and ML/dataset lineage metadata.

Seeds:
  - detection_methods (from database/seeds/detection_methods.json)
  - molecules (from database/seeds/molecules.json)
  - dataset_versions (from pipelines/config/source_registry.yaml + data/metadata/dataset_inventory.json)
  - ml_datasets (from data/training/*/manifest.json)
  - model_versions (from models/registry.json)
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db.database import SessionLocal, init_db
from app.db.models import DataSource, DatasetVersion, DetectionMethod, MLDataset, ModelVersion, Molecule
from pipelines.extract.safe_extractor import load_source_registry, sha256_file


def seed_all() -> dict[str, int]:
    init_db()
    counts = {"detection_methods": 0, "molecules": 0, "dataset_versions": 0, "ml_datasets": 0, "model_versions": 0}

    with SessionLocal() as db:
        # 1. Detection methods
        dm_rows = json.loads((ROOT / "database" / "seeds" / "detection_methods.json").read_text(encoding="utf-8"))
        for item in dm_rows:
            rec = db.get(DetectionMethod, item["method_key"]) or DetectionMethod(method_key=item["method_key"])
            rec.method_name = item["method_name"]
            rec.description = item["description"]
            rec.required_inputs_json = json.dumps(item.get("required_inputs", []))
            rec.is_supported = bool(item.get("is_supported", True))
            db.add(rec)
            counts["detection_methods"] += 1

        # 2. Molecules
        mol_rows = json.loads((ROOT / "database" / "seeds" / "molecules.json").read_text(encoding="utf-8"))
        for item in mol_rows:
            rec = db.get(Molecule, item["chemical_formula"]) or Molecule(chemical_formula=item["chemical_formula"])
            rec.molecule_name = item["molecule_name"]
            rec.molecular_mass_u = item.get("molecular_mass_u")
            rec.description = item.get("description")
            rec.scientific_relevance = item.get("scientific_relevance")
            rec.abiotic_context = item.get("abiotic_context")
            rec.diagnostic_bands_um = item.get("diagnostic_bands_um")
            db.add(rec)
            counts["molecules"] += 1

        db.commit()

        # 3. Dataset versions from source_registry + actual files
        inv_map = {}
        inv_path = ROOT / "data" / "metadata" / "dataset_inventory.json"
        if inv_path.exists():
            inv = json.loads(inv_path.read_text(encoding="utf-8"))
            inv_map = {d["file_path"]: d for d in inv.get("datasets", [])}

        reg = load_source_registry()
        for sid, cfg in reg["sources"].items():
            if not db.get(DataSource, sid):
                continue
            snap = cfg.get("local_snapshot")
            if not snap:
                continue
            path = ROOT / snap
            if not path.exists():
                continue
            checksum = sha256_file(path)
            version = checksum[:12]
            existing = db.scalar(
                select(DatasetVersion).where(DatasetVersion.source_id == sid, DatasetVersion.version == version)
            )
            rec = existing or DatasetVersion(source_id=sid, version=version)
            meta = inv_map.get(snap.replace("\\", "/"), {})
            rec.dataset_name = path.name
            rec.storage_uri = snap.replace("\\", "/")
            rec.file_format = path.suffix.lstrip(".").lower() or "bin"
            rec.checksum_sha256 = checksum
            rec.size_bytes = path.stat().st_size
            rec.row_count = meta.get("row_count")
            rec.schema_version = reg.get("schema_version", "1.0.0")
            rec.validation_status = "valid"
            db.add(rec)
            counts["dataset_versions"] += 1

        # 4. ML datasets from data/training/*/manifest.json
        train_root = ROOT / "data" / "training"
        if train_root.exists():
            for mf in sorted(train_root.glob("*/manifest.json")):
                m = json.loads(mf.read_text(encoding="utf-8"))
                ds_id = m.get("dataset_id", mf.parent.name)
                ver = "1.0.0"
                existing = db.scalar(
                    select(MLDataset).where(MLDataset.dataset_name == ds_id, MLDataset.dataset_version == ver)
                )
                rec = existing or MLDataset(dataset_name=ds_id, dataset_version=ver)
                splits = m.get("splits", {})
                rec.scientific_task = (
                    "transit_candidate_classification" if "kepler" in ds_id
                    else "habitability_proxy_classification" if "habitability" in ds_id
                    else "catalog_anomaly_detection"
                )
                rec.storage_uri = str(mf.parent.relative_to(ROOT).as_posix())
                rec.feature_schema_json = json.dumps(m.get("feature_columns", []))
                rec.target_definition = m.get("target_definition", "unsupervised")
                rec.split_strategy_json = json.dumps({
                    "group_column": m.get("group_column"),
                    "seed": m.get("random_seed"),
                    "zero_group_leakage": m.get("leakage_verified_zero_group_overlap"),
                })
                rec.training_count = int(splits.get("train", {}).get("rows", m.get("complete_cases", 0)))
                rec.validation_count = int(splits.get("val", {}).get("rows", 0))
                rec.test_count = int(splits.get("test", {}).get("rows", 0))
                rec.checksum_sha256 = m.get("source_sha256")
                db.add(rec)
                counts["ml_datasets"] += 1

        # 5. Model versions from models/registry.json
        reg_path = ROOT / "models" / "registry.json"
        if reg_path.exists():
            models = json.loads(reg_path.read_text(encoding="utf-8"))
            for m in models:
                name = m["name"]
                ver = m["version"]
                existing = db.scalar(
                    select(ModelVersion).where(ModelVersion.model_name == name, ModelVersion.version == ver)
                )
                rec = existing or ModelVersion(model_name=name, version=ver)
                rec.kind = m.get("kind", "baseline")
                rec.architecture = m.get("architecture")
                rec.dataset_version_label = m.get("training_dataset_version")
                rec.artifact_uri = m.get("artifact_path")
                rec.artifact_checksum = m.get("artifact_checksum")
                rec.evaluation_metrics_json = json.dumps(m.get("test_metrics") or m.get("validation_metrics") or m.get("metrics") or {})
                rec.scientific_limitations = m.get("limitations")
                rec.approval_status = m.get("approval_status", m.get("status", "research"))
                t_raw = m.get("training_date")
                if t_raw:
                    try:
                        rec.trained_at = datetime.fromisoformat(t_raw)
                    except ValueError:
                        pass
                db.add(rec)
                counts["model_versions"] += 1

        db.commit()
    return counts


if __name__ == "__main__":
    print(json.dumps(seed_all(), indent=2))
