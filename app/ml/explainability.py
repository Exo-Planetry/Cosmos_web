import math


def explain_tabular(features: dict, score: float) -> dict:
    refs = {"pl_rade": 1.0, "pl_masse": 1.0, "pl_eqt": 288.0, "pl_insol": 1.0, "pl_orbper": 365.25}
    out = []
    for k, ref in refs.items():
        raw = features.get(k)
        if raw in (None, "") or isinstance(raw, bool):
            continue
        try:
            val = float(raw)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(val):
            continue
        delta = abs(val - ref) / (abs(ref) + 1e-9)
        direction = "close_to_earth_ref" if delta < 0.75 else "differs_from_earth_ref"
        out.append(
            {
                "feature": k,
                "value": val,
                "reference": ref,
                "effect": direction,
                "magnitude": round(min(delta, 2.0), 3),
            }
        )
    return {
        "status": "interpretable_baseline",
        "global_score": score,
        "features": out,
        "note": "Reference comparison baseline; SHAP requires a trained tree model artifact.",
    }
