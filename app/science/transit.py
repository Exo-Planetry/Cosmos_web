import logging
import numpy as np

logger = logging.getLogger(__name__)


def _bls(time: np.ndarray, flux: np.ndarray):
    try:
        from astropy.timeseries import BoxLeastSquares
    except ImportError:
        logger.debug("astropy not installed; falling back to baseline transit estimator")
        return None
    try:
        span = float(np.ptp(time))
        if span <= 0.1:
            return None
        min_period = max(span / 50.0, 0.05)
        max_period = max(span / 1.5, min_period * 2.0)
        periods = np.linspace(min_period, max_period, 300)
        max_dur = min_period * 0.8
        raw_durs = np.array([0.02, 0.05, 0.1, 0.2, 0.4])
        durations = raw_durs[raw_durs < max_dur]
        if durations.size == 0:
            durations = np.array([max(max_dur * 0.5, 1e-3)])
        model = BoxLeastSquares(time, flux)
        power = model.power(periods, durations)
        i = int(np.nanargmax(power.power))
        return {
            "period_days": float(power.period[i]),
            "duration_days": float(power.duration[i]),
            "power": float(power.power[i]),
            "depth": float(power.depth[i]),
            "transit_time": float(power.transit_time[i]),
        }
    except Exception as exc:
        logger.warning("BLS transit fit failed: %s", exc)
        return None


def analyze_transit(values, time=None):
    y = np.asarray(values, dtype=float)
    if time is not None:
        t = np.asarray(time, dtype=float)
        if t.shape != y.shape:
            raise ValueError("time and values must have the same length")
    else:
        t = np.arange(y.size, dtype=float)

    mask = np.isfinite(y) & np.isfinite(t)
    t, y = t[mask], y[mask]
    if y.size < 8:
        return {
            "status": "InsufficientData",
            "method": "BLS",
            "candidate_support": 0.0,
            "data_status": "User supplied",
        }

    order = np.argsort(t)
    t, y = t[order], y[order]

    # Normalize relative to baseline median to preserve physical fractional transit depth
    baseline = float(np.median(y))
    if abs(baseline) > 1e-12:
        norm = y / baseline
    else:
        norm = y + 1.0

    mad = float(np.median(np.abs(norm - np.median(norm))))
    sigma = 1.4826 * mad if mad > 1e-12 else float(np.std(norm))
    depth = float(max(0.0, 1.0 - np.min(norm)))
    snr = float(depth / max(sigma, 1e-12))

    fit = _bls(t, norm)
    support = float(np.clip(snr / 10.0, 0.0, 1.0)) if not fit else float(np.clip(fit["depth"] / max(sigma, 1e-6) / 10.0, 0.0, 1.0))

    odd_even = {"status": "Requires_BLS_period", "difference_ppm": None}
    if fit and fit.get("period_days", 0) > 0:
        p = fit["period_days"]
        t0 = fit.get("transit_time", t[0])
        dur = fit.get("duration_days", p * 0.05)
        phase = ((t - t0 + 0.5 * p) % p) - 0.5 * p
        in_transit = np.abs(phase) <= 0.5 * dur
        epochs = np.floor((t - t0 + 0.5 * p) / p).astype(int)
        odd_vals = norm[in_transit & (epochs % 2 == 1)]
        even_vals = norm[in_transit & (epochs % 2 == 0)]
        if odd_vals.size > 0 and even_vals.size > 0:
            diff = abs(float(np.mean(odd_vals) - np.mean(even_vals)))
            odd_even = {
                "status": "Pass" if diff < 3.0 * max(sigma, 1e-6) else "Review",
                "difference_ppm": round(diff * 1e6, 1),
            }

    result = {
        "status": "Success",
        "method": "Astropy BoxLeastSquares" if fit else "Baseline depth/SNR estimator",
        "candidate_support": round(support, 4),
        "metrics": {
            "points": int(norm.size),
            "depth_estimate": round(depth, 6),
            "depth_ppm": round(depth * 1e6, 1),
            "snr_proxy": round(snr, 3),
        },
        "data_status": "Observed/user supplied",
        "checks": {
            "odd_even": odd_even,
            "secondary_eclipse": {
                "status": "Not_conclusive",
                "note": "Requires phase coverage and validated detrending.",
            },
            "ttv": {"status": "Requires_multiple_transits"},
        },
    }
    if fit:
        result["bls"] = fit
    return result
