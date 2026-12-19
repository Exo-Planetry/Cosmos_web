import math
import numpy as np

G = 6.67430e-11
AU = 1.495978707e11
MSUN = 1.98847e30
MEARTH = 5.9722e24
REARTH = 6.371e6
# Exact coefficient for M_p sin(i) [M_jup] = 0.00492035 * K [m/s] * P [days]^(1/3) * M_star [M_sun]^(2/3)
RV_MASS_COEFF_MJUP = 0.00492035


def _pos_float(v):
    if v in (None, "") or isinstance(v, bool):
        return None
    try:
        n = float(v)
        return n if math.isfinite(n) and n > 0 else None
    except (TypeError, ValueError):
        return None


def planet_physics(radius_earth, mass_earth, period_days, star_mass=1.0):
    r_e = _pos_float(radius_earth)
    m_e = _pos_float(mass_earth)
    p_d = _pos_float(period_days)
    m_s = _pos_float(star_mass) or 1.0

    out = {"status": "Derived"}
    if r_e is not None and m_e is not None:
        r = r_e * REARTH
        m = m_e * MEARTH
        out["density_g_cm3"] = float((m / ((4.0 / 3.0) * np.pi * r**3)) / 1000.0)
        out["surface_gravity_m_s2"] = float(G * m / r**2)
        out["escape_velocity_km_s"] = float(np.sqrt(2.0 * G * m / r) / 1000.0)
    if p_d is not None:
        out["semi_major_axis_au"] = float(
            ((G * (m_s * MSUN) * (p_d * 86400.0) ** 2 / (4.0 * np.pi**2)) ** (1.0 / 3.0)) / AU
        )
    return out


def _kepler(M, e):
    if not (0.0 <= e < 1.0):
        raise ValueError("Eccentricity must satisfy 0 <= e < 1")
    M_arr = np.asarray(M, dtype=float)
    is_scalar = M_arr.ndim == 0
    M_arr = np.atleast_1d(M_arr)
    E = M_arr.copy() if e < 0.8 else np.full_like(M_arr, np.pi)
    for _ in range(30):
        f = E - e * np.sin(E) - M_arr
        fp = 1.0 - e * np.cos(E)
        step = f / np.where(np.abs(fp) < 1e-12, 1e-12, fp)
        E -= step
        if np.max(np.abs(step)) < 1e-10:
            break
    return float(E[0]) if is_scalar else E


def keplerian_rv(time, values, star_mass=1.0):
    """Fit a single-planet circular Keplerian RV curve.
    Units: time [days], values [m/s], star_mass [M_sun].
    """
    m_s = _pos_float(star_mass) or 1.0
    t = np.asarray(time, dtype=float)
    y = np.asarray(values, dtype=float)
    if t.shape != y.shape:
        raise ValueError("time and values must have the same length")
    mask = np.isfinite(t) & np.isfinite(y)
    t, y = t[mask], y[mask]
    if y.size < 5:
        return {"status": "InsufficientData", "candidate_support": 0.0, "method": "Keplerian baseline"}

    order = np.argsort(t)
    t, y = t[order], y[order]
    span = float(np.ptp(t))
    if span <= 0:
        return {"status": "InsufficientData", "candidate_support": 0.0, "method": "Keplerian baseline"}

    diffs = np.diff(t)
    pos_diffs = diffs[diffs > 0]
    dt = float(np.median(pos_diffs)) if pos_diffs.size else 1.0
    min_freq = 1.0 / max(span, 1e-3)
    max_freq = max(0.5 / max(dt, 1e-3), min_freq * 2.0)
    freqs = np.linspace(min_freq, max_freq, 300)

    best = None
    for f in freqs:
        X = np.column_stack([np.sin(2 * np.pi * f * t), np.cos(2 * np.pi * f * t), np.ones_like(t)])
        coef = np.linalg.lstsq(X, y, rcond=None)[0]
        resid = y - X @ coef
        rss = float(np.mean(resid**2))
        if best is None or rss < best[0]:
            best = (rss, f, coef, resid)

    rss, f, coef, resid = best
    period = 1.0 / f
    amp = float(np.hypot(coef[0], coef[1]))
    var_y = float(np.var(y))
    r2 = float(np.clip(1.0 - (rss / var_y) if var_y > 1e-18 else 0.0, 0.0, 1.0))
    mass_mj = amp * (period ** (1.0 / 3.0)) * (m_s ** (2.0 / 3.0)) * RV_MASS_COEFF_MJUP if amp > 0 else 0.0
    return {
        "status": "Success",
        "method": "Keplerian circular baseline + least squares",
        "candidate_support": round(r2, 4),
        "r_squared": round(r2, 4),
        "period_days": float(period),
        "semi_amplitude": amp,
        "systemic_velocity": float(coef[2]),
        "residual_rms": float(np.sqrt(rss)),
        "planet_mass_mjup_estimate": float(mass_mj),
        "model": "single-planet circular; eccentric/multi-planet Bayesian fit is a research extension",
    }
