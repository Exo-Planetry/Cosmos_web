import math


def _circle_overlap_area(r_star: float, r_planet: float, d: float) -> float:
    """Exact area of intersection of two circles (radius r_star, r_planet) separated by d."""
    if d >= r_star + r_planet:
        return 0.0
    if d <= abs(r_star - r_planet):
        return math.pi * min(r_star, r_planet) ** 2
    r1, r2 = r_star, r_planet
    d2 = d * d
    part1 = r1 * r1 * math.acos(max(-1.0, min(1.0, (d2 + r1 * r1 - r2 * r2) / (2 * d * r1))))
    part2 = r2 * r2 * math.acos(max(-1.0, min(1.0, (d2 + r2 * r2 - r1 * r1) / (2 * d * r2))))
    rad = (-d + r1 + r2) * (d + r1 - r2) * (d - r1 + r2) * (d + r1 + r2)
    part3 = 0.5 * math.sqrt(max(0.0, rad))
    return part1 + part2 - part3


def _limb_darkening_factor(mu: float, u1: float, u2: float) -> float:
    one_minus_mu = max(0.0, 1.0 - mu)
    return 1.0 - u1 * one_minus_mu - u2 * (one_minus_mu**2)


def simulate_transit_curve(
    rp_rs: float = 0.1,
    impact_param: float = 0.2,
    u1: float = 0.3,
    u2: float = 0.2,
    planet_position_pct: float = 50.0,
    num_points: int = 81,
) -> dict:
    """Simulate a normalized transit light curve with quadratic limb darkening.

    Args:
        rp_rs: Planet-to-star radius ratio (R_p / R_*), clamped to [0.005, 0.35].
        impact_param: Sky-projected impact parameter b = a cos(i) / R_*, clamped to [0, 1.1].
        u1, u2: Quadratic limb darkening coefficients.
        planet_position_pct: Marker position across [-1.5, +1.5] R_* mapped from [0, 100]%.
        num_points: Number of phase samples in the returned curve.
    """
    k = max(0.005, min(0.35, float(rp_rs)))
    b = max(0.0, min(1.1, float(impact_param)))
    u1_c = max(0.0, min(1.0, float(u1)))
    u2_c = max(-0.5, min(1.0, float(u2)))
    pos_pct = max(0.0, min(100.0, float(planet_position_pct)))
    n = max(21, min(201, int(num_points)))

    # Disk-integrated normalization factor for quadratic limb darkening:
    # I_total = pi * (1 - u1/3 - u2/6)
    norm = math.pi * max(0.1, 1.0 - u1_c / 3.0 - u2_c / 6.0)

    def flux_at_x(x: float) -> float:
        d = math.hypot(x, b)
        area = _circle_overlap_area(1.0, k, d)
        if area <= 0.0:
            return 1.0
        # Approximate local stellar intensity at center of planet overlap
        mu = math.sqrt(max(0.0, 1.0 - min(d, 0.999) ** 2))
        intensity = _limb_darkening_factor(mu, u1_c, u2_c)
        return max(0.0, 1.0 - (area * intensity) / norm)

    curve = []
    min_flux = 1.0
    for i in range(n):
        pct = (i / (n - 1)) * 100.0
        x = -1.6 + (pct / 100.0) * 3.2
        fl = flux_at_x(x)
        if fl < min_flux:
            min_flux = fl
        curve.append(
            {
                "position_pct": round(pct, 1),
                "x_rstar": round(x, 3),
                "flux": round(fl, 6),
                "dip_percent": round((1.0 - fl) * 100.0, 4),
            }
        )

    current_x = -1.6 + (pos_pct / 100.0) * 3.2
    current_flux = flux_at_x(current_x)
    geometric_depth_pct = (k**2) * 100.0
    max_depth_pct = (1.0 - min_flux) * 100.0

    return {
        "rp_rs": round(k, 4),
        "impact_param": round(b, 3),
        "u1": round(u1_c, 3),
        "u2": round(u2_c, 3),
        "current_position_pct": round(pos_pct, 1),
        "current_x_rstar": round(current_x, 3),
        "current_flux": round(current_flux, 6),
        "geometric_depth_percent": round(geometric_depth_pct, 4),
        "max_depth_percent": round(max_depth_pct, 4),
        "max_depth_ppm": round(max_depth_pct * 10_000.0, 1),
        "curve": curve,
        "note": "Simplified analytical transit model with quadratic limb darkening; not an observational light curve.",
    }
