"""Scientific unit normalization and astronomical time-system utilities."""

from __future__ import annotations

import math
from typing import Any

# Physical constants (IAU 2015 / CODATA 2018)
G_SI = 6.67430e-11          # m^3 kg^-1 s^-2
AU_M = 1.495978707e11       # m
R_SUN_M = 6.957e8           # m
M_SUN_KG = 1.98847e30       # kg
T_SUN_K = 5772.0            # IAU nominal solar effective temperature (K)
R_EARTH_M = 6.371e6         # m (mean volumetric)
M_EARTH_KG = 5.9722e24      # kg
R_JUP_TO_EARTH = 11.209     # equatorial
M_JUP_TO_EARTH = 317.828

# NASA Kepler BKJD epoch = BJD - 2454833.0
BKJD_TO_BJD_OFFSET = 2454833.0
# TESS BTJD epoch = BJD - 2457000.0
BTJD_TO_BJD_OFFSET = 2457000.0

CANONICAL_UNITS: dict[str, str] = {
    "mass_earth": "M_earth",
    "radius_earth": "R_earth",
    "stellar_mass_solar": "M_sun",
    "stellar_radius_solar": "R_sun",
    "stellar_luminosity_solar": "L_sun",
    "semi_major_axis_au": "AU",
    "distance_pc": "pc",
    "temperature_k": "K",
    "density_g_cm3": "g/cm^3",
    "surface_gravity_m_s2": "m/s^2",
    "escape_velocity_km_s": "km/s",
    "orbital_period_days": "days",
    "transit_duration_hours": "hours",
    "transit_depth_fraction": "fraction",
    "transit_depth_ppm": "ppm",
    "rv_amplitude_m_s": "m/s",
    "wavelength_um": "um",
    "ra_deg": "deg",
    "dec_deg": "deg",
}


def safe_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str) and value.strip().lower() in ("", "nan", "null", "none", "inf", "-inf"):
        return None
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def log_lum_to_solar(log10_lum: Any) -> float | None:
    """Convert NASA st_lum [log10(L/L_sun)] to linear L/L_sun."""
    val = safe_float(log10_lum)
    if val is None:
        return None
    if val > 10.0 or val < -10.0:
        return None
    return 10.0 ** val


def trandep_percent_to_fraction(percent_val: Any) -> float | None:
    """Convert NASA pscomppars/ps transit depth [%] to dimensionless fraction."""
    val = safe_float(percent_val)
    if val is None or val < 0:
        return None
    return val / 100.0


def trandep_ppm_to_fraction(ppm_val: Any) -> float | None:
    """Convert Kepler KOI / TESS TOI transit depth [ppm] to dimensionless fraction."""
    val = safe_float(ppm_val)
    if val is None or val < 0:
        return None
    return val / 1_000_000.0


def trandep_percent_to_ppm(percent_val: Any) -> float | None:
    val = safe_float(percent_val)
    if val is None or val < 0:
        return None
    return val * 10_000.0


def bkjd_to_bjd(bkjd: Any) -> float | None:
    """Convert Kepler Barycentric Julian Date (BKJD = BJD - 2454833.0) to BJD."""
    val = safe_float(bkjd)
    return None if val is None else val + BKJD_TO_BJD_OFFSET


def btjd_to_bjd(btjd: Any) -> float | None:
    """Convert TESS Barycentric Julian Date (BTJD = BJD - 2457000.0) to BJD."""
    val = safe_float(btjd)
    return None if val is None else val + BTJD_TO_BJD_OFFSET


def classify_mass_provenance(prov: str | None) -> str:
    """Distinguish true measured mass from minimum mass (Msini) or unknown."""
    if not prov or not isinstance(prov, str):
        return "unknown"
    p = prov.strip().lower()
    if p == "mass":
        return "true_mass"
    if "msini" in p or "m*sin" in p or "msin(i)" in p:
        return "minimum_mass_msini"
    if "theoretical" in p or "model" in p:
        return "model_estimated"
    return prov.strip()


def jup_radius_to_earth(r_jup: Any) -> float | None:
    val = safe_float(r_jup)
    return None if val is None else val * R_JUP_TO_EARTH


def jup_mass_to_earth(m_jup: Any) -> float | None:
    val = safe_float(m_jup)
    return None if val is None else val * M_JUP_TO_EARTH
