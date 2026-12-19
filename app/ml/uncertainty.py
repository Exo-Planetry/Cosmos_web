import math
import numpy as np

MAX_BOOTSTRAP_SAMPLES = 10_000


def bootstrap_mean(values, n: int = 1000, seed: int = 42) -> dict:
    n_safe = int(n)
    if n_safe < 10 or n_safe > MAX_BOOTSTRAP_SAMPLES:
        raise ValueError(f"Bootstrap sample count n must be between 10 and {MAX_BOOTSTRAP_SAMPLES}")
    x = np.asarray(values, dtype=float)
    x = x[np.isfinite(x)]
    if x.size == 0:
        return {"status": "InsufficientData"}
    if x.size == 1:
        val = float(x[0])
        return {
            "status": "InsufficientData",
            "reason": "Need at least 2 finite values to compute variance/CI",
            "mean": val,
        }
    rng = np.random.default_rng(seed)
    chunk_size = max(1, min(n_safe, 200_000 // max(1, int(x.size))))
    means_list = []
    remaining = n_safe
    while remaining > 0:
        k = min(chunk_size, remaining)
        means_list.append(rng.choice(x, (k, x.size), replace=True).mean(axis=1))
        remaining -= k
    means = np.concatenate(means_list)
    std_val = float(x.std(ddof=1))
    return {
        "status": "Success",
        "mean": float(x.mean()),
        "std": std_val if math.isfinite(std_val) else 0.0,
        "ci95": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))],
        "samples": n_safe,
        "method": "bootstrap",
    }
