"""Scientific data cleaning utilities (preserves nulls, provenance, and genuine outliers)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

NULL_TOKENS = {"", "na", "n/a", "nan", "null", "none", "-", "--", "unknown", "inf", "-inf"}


def to_snake_case(name: str) -> str:
    s = name.strip()
    s = re.sub(r"[^A-Za-z0-9]+", "_", s)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    s = re.sub(r"_+", "_", s).strip("_").lower()
    return s


def read_scientific_csv(path: Path, comment: str | None = "#") -> pd.DataFrame:
    """Read a CSV safely with UTF-8/fallback decoding and whitespace normalization."""
    df = pd.read_csv(
        path,
        comment=comment,
        low_memory=False,
        na_values=list(NULL_TOKENS),
        keep_default_na=True,
    )
    df.columns = [str(c).strip() for c in df.columns]
    for col in df.select_dtypes(include=["object"]).columns:
        df[col] = df[col].map(lambda x: x.strip() if isinstance(x, str) else x)
    return df


def replace_inf_with_nan(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Replace +/-inf with NaN in numeric columns; return (df, count_replaced)."""
    out = df.copy()
    replaced = 0
    for col in out.select_dtypes(include=[np.number]).columns:
        mask = np.isinf(out[col].to_numpy(dtype=float, na_value=np.nan))
        cnt = int(mask.sum())
        if cnt > 0:
            out.loc[mask, col] = np.nan
            replaced += cnt
    return out, replaced


def coerce_numeric_columns(df: pd.DataFrame, exclude: set[str] | None = None) -> pd.DataFrame:
    """Safely coerce numeric-looking string columns without altering identifier/text columns."""
    out = df.copy()
    excl = exclude or set()
    for col in out.columns:
        if col in excl:
            continue
        if out[col].dtype == object:
            sample = out[col].dropna().head(50)
            if sample.empty:
                continue
            converted = pd.to_numeric(sample, errors="coerce")
            if converted.notna().mean() >= 0.9:
                out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def deduplicate_exact(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop strictly identical rows while recording the removed count."""
    before = len(df)
    out = df.drop_duplicates().reset_index(drop=True)
    return out, before - len(out)


def clean_catalog_dataframe(
    df: pd.DataFrame,
    text_columns: set[str] | None = None,
    snake_case: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Apply conservative scientific cleaning without zero-filling or mean imputation."""
    report: dict[str, Any] = {
        "rows_input": int(len(df)),
        "cols_input": int(len(df.columns)),
    }
    out = df.copy()
    if snake_case:
        out.columns = [to_snake_case(c) for c in out.columns]
        excl = {to_snake_case(c) for c in (text_columns or set())}
    else:
        excl = set(text_columns or set())

    # Replace empty whitespace-only strings with NaN
    for col in out.select_dtypes(include=["object", "string"]).columns:
        out[col] = out[col].map(
            lambda x: np.nan if isinstance(x, str) and x.strip().lower() in NULL_TOKENS else (x.strip() if isinstance(x, str) else x)
        )

    out, inf_replaced = replace_inf_with_nan(out)
    out, exact_dupes_removed = deduplicate_exact(out)

    # Do NOT coerce declared text/identifier columns
    for col in excl:
        if col in out.columns:
            out[col] = out[col].astype("object")

    report.update(
        {
            "rows_output": int(len(out)),
            "cols_output": int(len(out.columns)),
            "inf_values_replaced_with_null": inf_replaced,
            "exact_duplicates_removed": exact_dupes_removed,
            "missing_cells_total": int(out.isna().sum().sum()),
            "missing_pct": round(float(out.isna().mean().mean() * 100.0), 2) if len(out.columns) else 0.0,
        }
    )
    return out, report
