import math
import numpy as np

G = 6.67430e-11
C = 299792458.0
MSUN = 1.98847e30
PC = 3.085677581e16
RAD_TO_MAS = (180.0 * 3600.0 * 1000.0) / math.pi


def einstein_angle(mass_solar: float, lens_distance_pc: float, source_distance_pc: float) -> dict:
    if mass_solar < 0:
        raise ValueError("mass_solar must be non-negative")
    if lens_distance_pc <= 0 or source_distance_pc <= 0:
        raise ValueError("lens_distance_pc and source_distance_pc must be positive")
    if lens_distance_pc >= source_distance_pc:
        return {
            "status": "InvalidGeometry",
            "method": "Einstein angle geometry",
            "einstein_angle_mas": 0.0,
            "data_status": "Derived",
            "note": "Lens distance must be strictly less than source distance.",
        }
    Dl = lens_distance_pc * PC
    Ds = source_distance_pc * PC
    Dls = Ds - Dl
    theta = math.sqrt(4.0 * G * (mass_solar * MSUN) / (C**2) * Dls / (Dl * Ds))
    return {
        "status": "Success",
        "method": "Einstein angle geometry",
        "einstein_angle_mas": theta * RAD_TO_MAS,
        "data_status": "Derived",
        "note": "Geometry only; microlensing detection requires a time-series fit.",
    }


def paczynski(time, baseline=1.0, u0=0.2, t0=0.0, tE=10.0, blend=0.0):
    """Point-source point-lens Paczynski microlensing light curve.
    blend is the unlensed blend flux fraction f_b in [0, 1]; f_b=0 means no blending.
    """
    if tE <= 0:
        raise ValueError("Einstein crossing time tE must be positive")
    if not (0.0 <= blend <= 1.0):
        raise ValueError("blend fraction must satisfy 0 <= blend <= 1")
    t = np.asarray(time, dtype=float)
    u = np.sqrt(u0**2 + ((t - t0) / tE) ** 2)
    u_safe = np.maximum(u, 1e-12)
    A = (u_safe**2 + 2.0) / (u_safe * np.sqrt(u_safe**2 + 4.0))
    return baseline * (blend + (1.0 - blend) * A)
