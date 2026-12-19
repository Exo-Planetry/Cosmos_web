import math


def _f(v):
    if v in (None, "") or isinstance(v, bool):
        return None
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def similarity(d: dict) -> dict:
    parts = {}
    rade = _f(d.get("pl_rade"))
    if rade is not None:
        parts["radius"] = max(0.0, 1.0 - abs(rade - 1.0) / 3.0)
    masse = _f(d.get("pl_masse"))
    if masse is not None:
        parts["mass"] = max(0.0, 1.0 - abs(masse - 1.0) / 10.0)
    eqt = _f(d.get("pl_eqt"))
    if eqt is not None:
        parts["temperature"] = max(0.0, 1.0 - abs(eqt - 288.0) / 180.0)
    insol = _f(d.get("pl_insol"))
    if insol is not None:
        parts["stellar_flux"] = max(0.0, 1.0 - abs(insol - 1.0) / 2.0)
    score = sum(parts.values()) / len(parts) if parts else 0.0
    return {
        "score": round(score, 3),
        "components": {k: round(v, 3) for k, v in parts.items()},
        "data_status": "Derived",
    }
