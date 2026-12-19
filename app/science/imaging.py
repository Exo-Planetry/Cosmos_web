import numpy as np


def analyze_imaging(values) -> dict:
    x = np.asarray(values, dtype=float)
    x = x[np.isfinite(x)]
    if x.size < 5:
        return {"status": "InsufficientData", "candidate_support": 0.0}
    bg = float(np.median(x))
    mad = float(np.median(np.abs(x - bg)))
    noise = 1.4826 * mad if mad > 1e-12 else float(np.std(x))
    peak = float(np.max(x))
    snr = float((peak - bg) / max(noise, 1e-12))
    return {
        "status": "Success",
        "method": "MAD background SNR baseline",
        "candidate_support": round(float(np.clip(snr / 8.0, 0.0, 1.0)), 4),
        "snr": round(snr, 4),
        "background_median": bg,
        "noise_std": noise,
        "data_status": "Simulated/user supplied",
        "next_steps": ["ADI/RDI PSF subtraction", "speckle noise model"],
    }
