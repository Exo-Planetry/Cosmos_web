"""Tested scientific feature engineering with explicit assumptions and uncertainty propagation."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from app.science.habitability import classify_hz, compute_esi, habitable_zone_bounds
from pipelines.transform.units import (
    AU_M,
    G_SI,
    M_EARTH_KG,
    R_EARTH_M,
    R_SUN_M,
    T_SUN_K,
    safe_float,
)


def compute_density_g_cm3(mass_earth: Any, radius_earth: Any) -> float | None:
    m_e = safe_float(mass_earth)
    r_e = safe_float(radius_earth)
    if m_e is None or r_e is None or m_e <= 0 or r_e <= 0:
        return None
    m = m_e * M_EARTH_KG
    r = r_e * R_EARTH_M
    return (m / ((4.0 / 3.0) * math.pi * r**3)) / 1000.0


def compute_surface_gravity_m_s2(mass_earth: Any, radius_earth: Any) -> float | None:
    m_e = safe_float(mass_earth)
    r_e = safe_float(radius_earth)
    if m_e is None or r_e is None or m_e <= 0 or r_e <= 0:
        return None
    return G_SI * (m_e * M_EARTH_KG) / ((r_e * R_EARTH_M) ** 2)


def compute_escape_velocity_km_s(mass_earth: Any, radius_earth: Any) -> float | None:
    m_e = safe_float(mass_earth)
    r_e = safe_float(radius_earth)
    if m_e is None or r_e is None or m_e <= 0 or r_e <= 0:
        return None
    return math.sqrt(2.0 * G_SI * (m_e * M_EARTH_KG) / (r_e * R_EARTH_M)) / 1000.0


def compute_stellar_luminosity_solar(radius_solar: Any, teff_k: Any) -> float | None:
    r_s = safe_float(radius_solar)
    t_s = safe_float(teff_k)
    if r_s is None or t_s is None or r_s <= 0 or t_s <= 0:
        return None
    return (r_s**2) * ((t_s / T_SUN_K) ** 4)


def compute_incident_flux_earth(lum_solar: Any, semi_major_axis_au: Any) -> float | None:
    lum = safe_float(lum_solar)
    a = safe_float(semi_major_axis_au)
    if lum is None or a is None or lum <= 0 or a <= 0:
        return None
    return lum / (a**2)


def compute_equilibrium_temp_k(
    stellar_teff_k: Any,
    stellar_radius_solar: Any,
    semi_major_axis_au: Any,
    bond_albedo: float = 0.30,
) -> float | None:
    """Equilibrium temperature assuming full atmospheric heat redistribution (f = 1/4)."""
    t_s = safe_float(stellar_teff_k)
    r_s = safe_float(stellar_radius_solar)
    a_au = safe_float(semi_major_axis_au)
    if t_s is None or r_s is None or a_au is None or t_s <= 0 or r_s <= 0 or a_au <= 0:
        return None
    if not (0.0 <= bond_albedo < 1.0):
        raise ValueError("bond_albedo must satisfy 0 <= albedo < 1")
    r_m = r_s * R_SUN_M
    a_m = a_au * AU_M
    return t_s * math.sqrt(r_m / (2.0 * a_m)) * ((1.0 - bond_albedo) ** 0.25)


def compute_transit_depth_fraction(planet_radius_earth: Any, stellar_radius_solar: Any) -> float | None:
    r_p = safe_float(planet_radius_earth)
    r_s = safe_float(stellar_radius_solar)
    if r_p is None or r_s is None or r_p <= 0 or r_s <= 0:
        return None
    return ((r_p * R_EARTH_M) / (r_s * R_SUN_M)) ** 2


def propagate_mc_physics(
    mass_earth: float,
    mass_err: float,
    radius_earth: float,
    radius_err: float,
    n_samples: int = 2000,
    seed: int = 42,
) -> dict[str, Any]:
    """Reproducible Monte Carlo uncertainty propagation for density, gravity, and escape velocity."""
    rng = np.random.default_rng(seed)
    m_draws = rng.normal(mass_earth, max(abs(mass_err), 0.0), n_samples)
    r_draws = rng.normal(radius_earth, max(abs(radius_err), 0.0), n_samples)
    valid = (m_draws > 0) & (r_draws > 0)
    if valid.sum() < 10:
        return {"status": "insufficient_positive_draws", "valid_draws": int(valid.sum())}
    m = m_draws[valid] * M_EARTH_KG
    r = r_draws[valid] * R_EARTH_M
    dens = (m / ((4.0 / 3.0) * np.pi * r**3)) / 1000.0
    grav = G_SI * m / (r**2)
    vesc = np.sqrt(2.0 * G_SI * m / r) / 1000.0

    def _stats(arr: np.ndarray) -> dict[str, float]:
        return {
            "median": round(float(np.median(arr)), 4),
            "std": round(float(np.std(arr)), 4),
            "p16": round(float(np.percentile(arr, 16)), 4),
            "p84": round(float(np.percentile(arr, 84)), 4),
        }

    return {
        "status": "ok",
        "method": "monte_carlo",
        "seed": seed,
        "valid_draws": int(valid.sum()),
        "density_g_cm3": _stats(dens),
        "surface_gravity_m_s2": _stats(grav),
        "escape_velocity_km_s": _stats(vesc),
    }


def engineer_planet_features(row: dict[str, Any]) -> dict[str, Any]:
    """Derive scientific features while explicitly tracking observed vs. derived provenance."""
    rade = safe_float(row.get("pl_rade"))
    masse = safe_float(row.get("pl_bmasse")) or safe_float(row.get("pl_masse"))
    a_au = safe_float(row.get("pl_orbsmax"))
    st_rad = safe_float(row.get("st_rad"))
    st_teff = safe_float(row.get("st_teff"))
    obs_insol = safe_float(row.get("pl_insol"))
    obs_eqt = safe_float(row.get("pl_eqt"))
    obs_dens = safe_float(row.get("pl_dens"))

    provenance: dict[str, str] = {}
    lum = compute_stellar_luminosity_solar(st_rad, st_teff)
    if lum is not None:
        provenance["stellar_luminosity_solar"] = "derived_stefan_boltzmann"

    insol = obs_insol
    if insol is not None:
        provenance["incident_flux_earth"] = "observed_catalog"
    elif lum is not None and a_au is not None:
        insol = compute_incident_flux_earth(lum, a_au)
        if insol is not None:
            provenance["incident_flux_earth"] = "derived_L_over_a2"

    eqt = obs_eqt
    if eqt is not None:
        provenance["equilibrium_temp_k"] = "observed_catalog"
    elif st_teff is not None and st_rad is not None and a_au is not None:
        eqt = compute_equilibrium_temp_k(st_teff, st_rad, a_au, bond_albedo=0.30)
        if eqt is not None:
            provenance["equilibrium_temp_k"] = "derived_albedo_0.30_full_redistribution"

    dens = obs_dens
    if dens is not None:
        provenance["density_g_cm3"] = "observed_catalog"
    elif masse is not None and rade is not None:
        dens = compute_density_g_cm3(masse, rade)
        if dens is not None:
            provenance["density_g_cm3"] = "derived_mass_radius"

    grav = compute_surface_gravity_m_s2(masse, rade)
    vesc = compute_escape_velocity_km_s(masse, rade)
    hz_bounds = habitable_zone_bounds(st_teff, st_rad, lum) if (st_teff and 2600 <= st_teff <= 7200) else None
    hz_class = classify_hz(insol, eqt, st_teff or 5778.0)
    esi = compute_esi(rade, insol, eqt, masse)

    return {
        "stellar_luminosity_solar": round(lum, 6) if lum is not None else None,
        "incident_flux_earth": round(insol, 4) if insol is not None else None,
        "equilibrium_temp_k": round(eqt, 2) if eqt is not None else None,
        "density_g_cm3": round(dens, 4) if dens is not None else None,
        "surface_gravity_m_s2": round(grav, 4) if grav is not None else None,
        "escape_velocity_km_s": round(vesc, 4) if vesc is not None else None,
        "hz_class": hz_class,
        "esi_score": esi,
        "hz_bounds_au": (
            {
                "opt_inner": hz_bounds["optimistic_inner_au"],
                "con_inner": hz_bounds["conservative_inner_au"],
                "con_outer": hz_bounds["conservative_outer_au"],
                "opt_outer": hz_bounds["optimistic_outer_au"],
            }
            if hz_bounds
            else None
        ),
        "feature_provenance": provenance,
        "model_version": "physics_features_v1.0",
    }
