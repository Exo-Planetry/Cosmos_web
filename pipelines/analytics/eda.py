"""Reproducible exploratory data analysis across all COSMOS / HEES scientific modules."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
EDA_DIR = ROOT / "reports" / "eda"
FIG_DIR = EDA_DIR / "figures"


def _num_summary(s: pd.Series) -> dict[str, Any]:
    vals = pd.to_numeric(s, errors="coerce").dropna()
    if vals.empty:
        return {"count": 0}
    return {
        "count": int(len(vals)),
        "missing": int(s.isna().sum()),
        "mean": round(float(vals.mean()), 4),
        "median": round(float(vals.median()), 4),
        "std": round(float(vals.std()), 4),
        "min": round(float(vals.min()), 4),
        "p25": round(float(vals.quantile(0.25)), 4),
        "p75": round(float(vals.quantile(0.75)), 4),
        "max": round(float(vals.max()), 4),
    }


def generate_eda_reports() -> dict[str, Any]:
    EDA_DIR.mkdir(parents=True, exist_ok=True)
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    summary: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "modules": {},
        "figures": [],
        "scientific_caveats": [
            "Observational selection bias strongly favors short-period, large-radius planets (Transit/Kepler/TESS) and massive close-in planets (Radial Velocity).",
            "Correlation between planetary/stellar features does not imply causation.",
            "Habitability classifications reflect physical suitability under stated Kopparapu/PHL assumptions, not the probability of extraterrestrial life.",
        ],
    }

    # --- Exoplanets Catalog ---
    ex_path = PROCESSED / "catalog" / "exoplanets_clean.csv"
    if ex_path.exists():
        df = pd.read_csv(ex_path, low_memory=False)
        methods = df["discoverymethod"].value_counts().to_dict() if "discoverymethod" in df.columns else {}
        years = (
            df["disc_year"].dropna().astype(int).value_counts().sort_index().to_dict()
            if "disc_year" in df.columns
            else {}
        )
        hz = df["hz_class"].value_counts().to_dict() if "hz_class" in df.columns else {}
        mass_prov = (
            df["mass_provenance_class"].value_counts().to_dict()
            if "mass_provenance_class" in df.columns
            else {}
        )
        multi = df["sy_pnum"].dropna().astype(int).value_counts().sort_index().to_dict() if "sy_pnum" in df.columns else {}
        summary["modules"]["exoplanets"] = {
            "total_records": int(len(df)),
            "unique_planets": int(df["pl_name"].nunique()),
            "unique_hosts": int(df["hostname"].nunique()),
            "completeness_pct": round(float((1.0 - df.isna().mean().mean()) * 100.0), 2),
            "discovery_methods": {str(k): int(v) for k, v in methods.items()},
            "discoveries_by_year": {str(k): int(v) for k, v in years.items()},
            "hz_class_counts": {str(k): int(v) for k, v in hz.items()},
            "mass_provenance_counts": {str(k): int(v) for k, v in mass_prov.items()},
            "system_multiplicity": {str(k): int(v) for k, v in multi.items()},
            "distributions": {
                c: _num_summary(df[c])
                for c in ["pl_rade", "pl_bmasse", "pl_orbper", "pl_eqt", "pl_insol", "density_g_cm3", "esi_score", "sy_dist"]
                if c in df.columns
            },
        }

        # Chart 1: Discovery trends by year & method bar
        if years and methods:
            fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), dpi=130)
            ys = sorted(years.keys())
            cs = [years[y] for y in ys]
            axes[0].bar(ys, cs, color="#3b82f6", width=0.8)
            axes[0].set_title("Confirmed Exoplanet Discoveries by Year")
            axes[0].set_xlabel("Discovery Year")
            axes[0].set_ylabel("Planets Discovered")
            axes[0].grid(alpha=0.25)

            top_m = list(methods.items())[:7]
            axes[1].barh([m for m, _ in top_m][::-1], [c for _, c in top_m][::-1], color="#10b981")
            axes[1].set_title("Exoplanets by Discovery Method")
            axes[1].set_xlabel("Count")
            axes[1].grid(axis="x", alpha=0.25)
            plt.tight_layout()
            f1 = FIG_DIR / "discovery_trends.png"
            fig.savefig(f1)
            plt.close(fig)
            summary["figures"].append(str(f1.relative_to(ROOT).as_posix()))

        # Chart 2: Period-Radius distribution (log-log) colored by HZ class
        sub = df[["pl_orbper", "pl_rade", "hz_class"]].dropna()
        sub = sub[(sub["pl_orbper"] > 0) & (sub["pl_rade"] > 0)]
        if not sub.empty:
            fig, ax = plt.subplots(figsize=(7.5, 4.8), dpi=130)
            palette = {
                "Conservative HZ": "#10b981",
                "Optimistic HZ": "#84cc16",
                "Temperate (Est.)": "#06b6d4",
                "Too Hot": "#f97316",
                "Too Cold": "#60a5fa",
            }
            for cls, grp in sub.groupby("hz_class"):
                ax.scatter(
                    grp["pl_orbper"], grp["pl_rade"],
                    s=8, alpha=0.55, label=f"{cls} ({len(grp)})",
                    color=palette.get(str(cls), "#94a3b8"),
                )
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_xlabel("Orbital Period (days, log scale)")
            ax.set_ylabel("Planet Radius (Earth radii, log scale)")
            ax.set_title("Exoplanet Radius vs. Orbital Period (Selection-Biased)")
            ax.legend(fontsize=7, loc="upper left", framealpha=0.85)
            ax.grid(alpha=0.2)
            plt.tight_layout()
            f2 = FIG_DIR / "radius_period_distribution.png"
            fig.savefig(f2)
            plt.close(fig)
            summary["figures"].append(str(f2.relative_to(ROOT).as_posix()))

    # --- Stellar Hosts ---
    st_path = PROCESSED / "catalog" / "stellar_hosts_clean.csv"
    if st_path.exists():
        sdf = pd.read_csv(st_path, low_memory=False)
        summary["modules"]["stellar_hosts"] = {
            "unique_hosts": int(len(sdf)),
            "distributions": {
                c: _num_summary(sdf[c])
                for c in ["st_teff", "st_rad", "st_mass", "st_met", "st_logg", "sy_dist"]
                if c in sdf.columns
            },
        }

    # --- Detection (TOI + KOI) ---
    det: dict[str, Any] = {}
    toi_path = PROCESSED / "detection" / "tess_toi_clean.csv"
    if toi_path.exists():
        tdf = pd.read_csv(toi_path, low_memory=False)
        det["tess_toi"] = {
            "total": int(len(tdf)),
            "dispositions": {str(k): int(v) for k, v in tdf["tfopwg_disp"].value_counts(dropna=False).to_dict().items()},
        }
    koi_path = PROCESSED / "detection" / "kepler_koi_clean.csv"
    if koi_path.exists():
        kdf = pd.read_csv(koi_path, low_memory=False)
        det["kepler_koi"] = {
            "total": int(len(kdf)),
            "unique_kepid": int(kdf["kepid"].nunique()),
            "dispositions": {str(k): int(v) for k, v in kdf["koi_disposition"].value_counts(dropna=False).to_dict().items()},
        }
    summary["modules"]["detection"] = det

    # --- Habitability (PHL HWC) ---
    hwc_path = PROCESSED / "habitability" / "hwc_clean.csv"
    if hwc_path.exists():
        hdf = pd.read_csv(hwc_path, low_memory=False)
        summary["modules"]["habitability_hwc"] = {
            "total": int(len(hdf)),
            "p_habitable_proxy_counts": {str(k): int(v) for k, v in hdf["p_habitable"].value_counts(dropna=False).to_dict().items()},
            "p_type_counts": {str(k): int(v) for k, v in hdf["p_type"].value_counts(dropna=False).to_dict().items()},
            "p_esi_summary": _num_summary(hdf["p_esi"]) if "p_esi" in hdf.columns else {},
            "note": "P_HABITABLE=1/2 denotes PHL physical suitability proxy categories, not confirmed life.",
        }

    # --- Biosignatures / Atmospheric Spectra ---
    spec_path = PROCESSED / "biosignatures" / "atmospheric_spectra_clean.csv"
    obs_path = PROCESSED / "biosignatures" / "jwst_observations_summary_clean.csv"
    bio: dict[str, Any] = {}
    if spec_path.exists():
        sp = pd.read_csv(spec_path, low_memory=False)
        bio["spectra"] = {
            "total_unique_spectra": int(len(sp)),
            "unique_planets": int(sp["planet_name"].nunique()),
            "by_type": {str(k): int(v) for k, v in sp["spec_type"].value_counts().to_dict().items()},
            "top_instruments": {str(k): int(v) for k, v in sp["instrument"].value_counts().head(10).to_dict().items()},
            "wavelength_min_um": _num_summary(sp["min_wavelength_um"]) if "min_wavelength_um" in sp.columns else {},
            "wavelength_max_um": _num_summary(sp["max_wavelength_um"]) if "max_wavelength_um" in sp.columns else {},
        }
        fig, ax = plt.subplots(figsize=(7, 4), dpi=130)
        sp_counts = sp["spec_type"].value_counts()
        ax.bar(sp_counts.index.astype(str), sp_counts.values, color=["#6366f1", "#ec4899", "#14b8a6"])
        ax.set_title("Exoplanet Atmospheric Spectra Coverage by Type")
        ax.set_ylabel("Number of Spectra")
        ax.grid(axis="y", alpha=0.25)
        plt.tight_layout()
        f3 = FIG_DIR / "atmospheric_spectra_coverage.png"
        fig.savefig(f3)
        plt.close(fig)
        summary["figures"].append(str(f3.relative_to(ROOT).as_posix()))

    if obs_path.exists():
        odf = pd.read_csv(obs_path, low_memory=False)
        bio["jwst_observations"] = {
            "total": int(len(odf)),
            "by_event": {str(k): int(v) for k, v in odf["event"].value_counts(dropna=False).to_dict().items()},
            "by_status": {str(k): int(v) for k, v in odf["status"].value_counts(dropna=False).to_dict().items()},
        }
    summary["modules"]["biosignatures"] = bio

    # --- Solar System ---
    ss_path = PROCESSED / "solar_system" / "solar_system_bodies.csv"
    if ss_path.exists():
        ss = pd.read_csv(ss_path, low_memory=False)
        summary["modules"]["solar_system"] = {
            "total_bodies": int(len(ss)),
            "by_type": {str(k): int(v) for k, v in ss["body_type"].value_counts().to_dict().items()},
            "total_known_moons_snapshot_sum": int(ss["known_moons_snapshot"].fillna(0).sum()),
        }

    out_path = EDA_DIR / "eda_summary.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
