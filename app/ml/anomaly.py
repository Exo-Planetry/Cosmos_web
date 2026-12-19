import math
from threading import Lock
import numpy as np
from sklearn.ensemble import IsolationForest
from app.db.repository import list_planets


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
    _lock = Lock()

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
            "reference_rows": len(X),
            "prediction": "anomalous" if pred < 0 else "in_distribution",
            "decision_score": round(raw, 4),
        }
