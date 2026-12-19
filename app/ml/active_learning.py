import math


def uncertainty_priority(prediction: float, model_uncertainty: float) -> dict:
    p = float(prediction)
    u = float(model_uncertainty)
    if not (math.isfinite(p) and math.isfinite(u)):
        raise ValueError("prediction and model_uncertainty must be finite numbers")
    p_clamped = max(0.0, min(1.0, p))
    u_clamped = max(0.0, u)
    priority = u_clamped * (1.0 - abs(p_clamped - 0.5) * 2.0)
    return {
        "priority": round(priority, 4),
        "prediction": round(p_clamped, 4),
        "uncertainty": round(u_clamped, 4),
        "strategy": "review uncertain candidates first",
    }
