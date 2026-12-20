import math
from pathlib import Path
from threading import Lock
import numpy as np
from sklearn.ensemble import IsolationForest
from app.db.repository import list_planets

ARTIFACT_V2 = Path(__file__).resolve().parents[2] / "models" / "classical_ml" / "catalog_isolation_forest_v2.joblib"


def _finite(v):
    if v in (None, "") or isinstance(v, bool):
        return None
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


class CandidateAnomalyDetector:
    _model = None
    _fingerprint = None
    _v2_bundle = None
    _v2_attempted = False
    _lock = Lock()

    def _load_v2(self):
        if CandidateAnomalyDetector._v2_attempted:
            return CandidateAnomalyDetector._v2_bundle
        CandidateAnomalyDetector._v2_attempted = True
        if ARTIFACT_V2.exists():
            try:
                import joblib
                bundle = joblib.load(ARTIFACT_V2)
                if isinstance(bundle, dict) and "pipeline" in bundle and "features" in bundle:
                    CandidateAnomalyDetector._v2_bundle = bundle
            except Exception:
                CandidateAnomalyDetector._v2_bundle = None
        return CandidateAnomalyDetector._v2_bundle

    def _matrix(self) -> tuple[np.ndarray, int]:
        rows = list_planets(limit=2000, offset=0)
        X = []
        for r in rows:
            rade = _finite(r.get("pl_rade"))
            orbper = _finite(r.get("pl_orbper"))
            if rade is not None and orbper is not None:
                X.append([rade, orbper])
        arr = np.asarray(X, dtype=float) if X else np.empty((0, 2), dtype=float)
        fp = (len(rows), len(X), round(float(arr.sum()), 4) if arr.size else 0.0)
        return arr, fp

    def score(self, target: dict) -> dict:
        # Prefer versioned 6-feature IsolationForest v2 artifact when target provides all features
        bundle = self._load_v2()
        if bundle is not None:
            feats = bundle["features"]
            vec = []
            for f in feats:
                val = _finite(target.get(f))
                if val is None and f == "pl_bmasse":
                    val = _finite(target.get("pl_masse"))
                vec.append(val)
            if all(v is not None for v in vec):
                arr = np.asarray([vec], dtype=float)
                pipe = bundle["pipeline"]
                pred = int(pipe.predict(arr)[0])
                raw = float(pipe.decision_function(arr)[0])
                return {
                    "status": "Success",
                    "method": "IsolationForest",
                    "model_version": "2.0.0",
                    "features": feats,
                    "prediction": "anomalous" if pred < 0 else "in_distribution",
                    "decision_score": round(raw, 4),
                    "note": "Statistically unusual in catalog parameter space; not erroneous or confirmed habitable.",
                }

        rade = _finite(target.get("pl_rade"))
        orbper = _finite(target.get("pl_orbper"))
        if rade is None or orbper is None:
            return {
                "status": "unavailable",
                "reason": "Target is missing finite radius/period values",
                "method": "IsolationForest",
            }
        with self._lock:
            X, fp = self._matrix()
            if len(X) < 20:
                return {
                    "status": "unavailable",
                    "reason": "Reference snapshot does not yet contain >=20 complete radius/period vectors",
                    "method": "IsolationForest",
                }
            if CandidateAnomalyDetector._model is None or CandidateAnomalyDetector._fingerprint != fp:
                CandidateAnomalyDetector._model = IsolationForest(
                    n_estimators=250, contamination="auto", random_state=42
                ).fit(X)
                CandidateAnomalyDetector._fingerprint = fp
            pred = int(CandidateAnomalyDetector._model.predict([[rade, orbper]])[0])
            raw = float(CandidateAnomalyDetector._model.decision_function([[rade, orbper]])[0])
        return {
            "status": "Success",
            "method": "IsolationForest",
            "model_version": "1.0.0-fallback",
            "reference_rows": len(X),
            "prediction": "anomalous" if pred < 0 else "in_distribution",
            "decision_score": round(raw, 4),
        }
