import math
from typing import Optional

# Kopparapu et al. (2013, 2014) coefficients for 1 M_earth planet:
# S_eff = S_eff_sun + a*T* + b*T*^2 + c*T*^3 + d*T*^4, where T* = T_eff - 5780 K
_KOPPARAPU_COEFFS = {
    "recent_venus": (1.776, 2.136e-4, 2.533e-8, -1.332e-11, -3.097e-15),
    "runaway_greenhouse": (1.107, 1.332e-4, 1.580e-8, -8.308e-12, -1.931e-15),
    "maximum_greenhouse": (0.356, 6.171e-5, 1.698e-9, -3.198e-12, -5.575e-16),
    "early_mars": (0.320, 5.547e-5, 1.526e-9, -2.874e-12, -5.011e-16),
}


def _f(v) -> Optional[float]:
    if v in (None, "") or isinstance(v, bool):
        return None
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def _seff(limit_name: str, teff: float) -> float:
    s0, a, b, c, d = _KOPPARAPU_COEFFS[limit_name]
    t_clamped = max(2600.0, min(7200.0, teff))
    ts = t_clamped - 5780.0
    val = s0 + a * ts + b * ts**2 + c * ts**3 + d * ts**4
    return max(val, 0.05)


def habitable_zone_bounds(
    stellar_teff: float = 5778.0,
    stellar_radius: float = 1.0,
    stellar_luminosity: Optional[float] = None,
) -> dict:
    """Kopparapu et al. (2013/2014) polynomial habitable zone boundaries in AU.

    Returns both effective stellar flux limits (S_eff) and orbital distances (AU).
    """
    teff = max(2600.0, min(7200.0, float(stellar_teff or 5778.0)))
    if stellar_luminosity is not None and stellar_luminosity > 0:
        lum = float(stellar_luminosity)
    else:
        r_star = max(0.05, float(stellar_radius or 1.0))
        lum = (r_star**2) * ((teff / 5778.0) ** 4)

    s_rv = _seff("recent_venus", teff)
    s_rg = _seff("runaway_greenhouse", teff)
    s_mg = _seff("maximum_greenhouse", teff)
    s_em = _seff("early_mars", teff)

    return {
        "model": "Kopparapu et al. (2013/2014) 1 M_earth",
        "stellar_teff_k": round(teff, 1),
        "luminosity_solar": round(lum, 6),
        "flux_limits_seff": {
            "recent_venus": round(s_rv, 4),
            "runaway_greenhouse": round(s_rg, 4),
            "maximum_greenhouse": round(s_mg, 4),
            "early_mars": round(s_em, 4),
        },
        "optimistic_inner_au": round(math.sqrt(lum / s_rv), 4),
        "conservative_inner_au": round(math.sqrt(lum / s_rg), 4),
        "conservative_outer_au": round(math.sqrt(lum / s_mg), 4),
        "optimistic_outer_au": round(math.sqrt(lum / s_em), 4),
    }


def _esi_term(x: float, x0: float, weight: float) -> float:
    if x <= 0 or x0 <= 0:
        return 0.0
    base = 1.0 - abs((x - x0) / (x + x0))
    return max(0.0, base) ** weight


def compute_esi(
    radius_earth: Optional[float] = None,
    flux_earth: Optional[float] = None,
    equilibrium_temp_k: Optional[float] = None,
    mass_earth: Optional[float] = None,
) -> Optional[float]:
    """Compute the Earth Similarity Index (ESI) in [0, 1].

    Uses the standard PHL/Schulze-Makuch (2011) weighted geometric mean.
    Falls back gracefully to the 2-parameter (radius + flux/temp) ESI when mass is absent.
    """
    r = _f(radius_earth)
    s = _f(flux_earth)
    t = _f(equilibrium_temp_k)
    m = _f(mass_earth)

    terms: list[tuple[float, float]] = []
    if r is not None and r > 0:
        terms.append((_esi_term(r, 1.0, 0.57), 0.57))
        if m is not None and m > 0:
            # Bulk density in Earth units: m / r^3
            density_rel = m / (r**3)
            v_esc_rel = math.sqrt(m / r)
            terms.append((_esi_term(density_rel, 1.0, 1.07), 1.07))
            terms.append((_esi_term(v_esc_rel, 1.0, 0.70), 0.70))

    if s is not None and s > 0:
        # Flux-based ESI weight (standard 2-parameter HWC formulation)
        terms.append((_esi_term(s, 1.0, 0.70), 0.70))
        has_surface = True
    elif t is not None and t > 0:
        # Equilibrium temperature relative to Earth (~255 K)
        terms.append((_esi_term(t, 255.0, 5.58), 5.58))
        has_surface = True
    else:
        has_surface = False

    # Require at least one interior (radius/mass) AND one surface (flux/temp) parameter
    # so radius-only lava worlds never falsely rank at ESI = 1.0.
    if not has_surface or len(terms) < 2:
        return None
    prod = 1.0
    for val, _ in terms:
        prod *= val
    return round(float(max(0.0, min(1.0, prod ** (1.0 / len(terms))))), 3)


def classify_hz(
    flux_earth: Optional[float] = None,
    equilibrium_temp_k: Optional[float] = None,
    stellar_teff_k: float = 5778.0,
) -> str:
    s = _f(flux_earth)
    t = _f(equilibrium_temp_k)
    teff = _f(stellar_teff_k) or 5778.0
    if s is not None and s > 0:
        s_rv = _seff("recent_venus", teff)
        s_rg = _seff("runaway_greenhouse", teff)
        s_mg = _seff("maximum_greenhouse", teff)
        s_em = _seff("early_mars", teff)
        if s_mg <= s <= s_rg:
            return "Conservative HZ"
        if s_em <= s <= s_rv:
            return "Optimistic HZ"
        return "Too Hot" if s > s_rv else "Too Cold"
    if t is not None and t > 0:
        if 200 <= t <= 310:
            return "Temperate (Est.)"
        if 175 <= t <= 340:
            return "Marginal (Est.)"
        return "Too Hot" if t > 340 else "Too Cold"
    return "Unknown"


def assess_habitability(d: dict) -> dict:
    flux = _f(d.get("pl_insol"))
    if flux is None:
        flux = _f(d.get("stellar_flux"))
    temp = _f(d.get("pl_eqt"))
    if temp is None:
        temp = _f(d.get("equilibrium_temp_k"))
    rade = _f(d.get("pl_rade")) or _f(d.get("radius_earth"))
    masse = _f(d.get("pl_masse")) or _f(d.get("pl_bmasse")) or _f(d.get("mass_earth"))
    teff = _f(d.get("st_teff")) or 5778.0

    hz_class = classify_hz(flux, temp, teff)
    esi = compute_esi(rade, flux, temp, masse)

    score = 0.0
    if hz_class == "Conservative HZ":
        score += 0.55
    elif hz_class in ("Optimistic HZ", "Temperate (Est.)"):
        score += 0.35
    elif hz_class == "Marginal (Est.)":
        score += 0.2
    if temp is not None:
        if 200 <= temp <= 310:
            score += 0.45
        elif 175 <= temp <= 340:
            score += 0.25
    elif esi is not None:
        score += esi * 0.45

    classification = (
        "Potentially Habitable (Conservative)"
        if score >= 0.85
        else "Potentially Habitable (Optimistic)"
        if score >= 0.55
        else "Marginal HZ Context"
        if score >= 0.3
        else "Unfavorable"
    )
    return {
        "score": round(min(1.0, score), 3),
        "esi": esi,
        "hz_class": hz_class,
        "classification": classification,
        "warning": "Habitable-zone location and ESI are scientific estimates, not evidence of life.",
        "inputs": {"stellar_flux": flux, "equilibrium_temp_k": temp, "st_teff": teff},
        "data_status": "Derived via Kopparapu (2013/2014) HZ & ESI",
    }
