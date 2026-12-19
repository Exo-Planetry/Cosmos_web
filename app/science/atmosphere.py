import math
import numpy as np

MOLECULES = {"H2O": 1.0, "CO2": 0.8, "CH4": 0.7, "O2": 0.7, "O3": 0.9, "CO": 0.4, "NH3": 0.4, "SO2": 0.5}
TRACE_THRESHOLDS = {"CH4": 1e-6, "O3": 1e-7, "H2O": 1e-4, "O2": 1e-3, "CO2": 1e-4}


def analyze_atmosphere(composition: dict) -> dict:
    cleaned = {}
    for k, v in composition.items():
        val = float(v)
        if not math.isfinite(val) or val < 0:
            raise ValueError(f"Concentration for {k} must be a non-negative finite number")
        cleaned[str(k).upper()] = val

    present = [
        k for k, v in cleaned.items() if v >= TRACE_THRESHOLDS.get(k, 1e-3)
    ]

    # Normalized biosignature indicator combining bulk O2/H2O and trace CH4/O3 pairs
    o2 = min(cleaned.get("O2", 0.0), 1.0)
    h2o = min(cleaned.get("H2O", 0.0), 1.0)
    o3 = min(cleaned.get("O3", 0.0), 1.0)
    ch4 = min(cleaned.get("CH4", 0.0), 1.0)

    disequilibrium = 0.25 if (o2 >= 1e-3 or o3 >= 1e-7) and ch4 >= 1e-6 else 0.0
    bio = float(
        np.clip(
            min(o2 / 0.21, 1.0) * 0.25
            + min(o3 / 1e-6, 1.0) * 0.2
            + min(ch4 / 2e-6, 1.0) * 0.15
            + min(h2o / 0.01, 1.0) * 0.15
            + disequilibrium,
            0.0,
            1.0,
        )
    )
    return {
        "status": "Success",
        "method": "molecular composition & disequilibrium assessment",
        "molecules_detected": present,
        "potential_biosignature_evidence": round(bio, 4),
        "false_positive_context": ["Abiotic O2/O3 pathways", "Photochemistry", "Stellar activity"],
        "data_status": "User supplied/simulated",
        "warning": "Potential atmospheric indicators are not evidence of life.",
    }


def spectral_anomaly(values) -> dict:
    x = np.asarray(values, dtype=float)
    x = x[np.isfinite(x)]
    if x.size < 6:
        return {"status": "InsufficientData", "candidate_support": 0.0}
    med = float(np.median(x))
    mad = float(np.median(np.abs(x - med)))
    scale = 1.4826 * mad if mad > 1e-12 else float(np.std(x))
    z = np.abs((x - med) / max(scale, 1e-12))
    frac = float(np.mean(z > 3.0))
    return {
        "status": "Success",
        "method": "MAD robust spectral anomaly baseline",
        "candidate_support": round(float(np.clip(frac * 2.0, 0.0, 1.0)), 4),
        "anomalous_fraction": round(frac, 4),
        "data_status": "User supplied",
    }
