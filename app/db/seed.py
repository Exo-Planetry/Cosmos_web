import ast
import csv
import json
import math
from pathlib import Path
from sqlalchemy import select
from app.db.database import SessionLocal, init_db
from app.db.models import Planet

BASE = Path(__file__).resolve().parents[2]


def _fl(v):
    if v in ("", None):
        return None
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def _row_completeness(row: dict) -> int:
    keys = (
        "pl_orbper",
        "pl_rade",
        "pl_orbeccen",
        "pl_orbincl",
        "pl_trandep",
        "pl_trandur",
        "pl_ratdor",
        "pl_ratror",
    )
    return sum(1 for k in keys if row.get(k) not in ("", None))


def _safe_parse_payload(raw: str) -> dict | None:
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        try:
            parsed = ast.literal_eval(raw)
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None


def repair_corrupted_payloads() -> int:
    """Convert any legacy single-quoted Python dict strings in planets.payload_json to valid JSON."""
    init_db()
    fixed = 0
    with SessionLocal() as db:
        for p in db.scalars(select(Planet)).all():
            if not p.payload_json:
                continue
            try:
                json.loads(p.payload_json)
            except json.JSONDecodeError:
                parsed = _safe_parse_payload(p.payload_json)
                if parsed is not None:
                    p.payload_json = json.dumps(parsed, default=str)
                    fixed += 1
        if fixed:
            db.commit()
    return fixed


def seed_reference(max_rows: int = 500) -> int:
    init_db()
    repair_corrupted_payloads()
    path = BASE / "data" / "reference" / "transit_catalog.csv"
    if not path.exists():
        return 0

    best_rows: dict[str, dict] = {}
    with path.open(newline="", encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            name = (row.get("pl_name") or "").strip()
            if not name:
                continue
            existing = best_rows.get(name)
            if existing is None or _row_completeness(row) > _row_completeness(existing):
                best_rows[name] = dict(row)

    count = 0
    with SessionLocal() as db:
        existing_names = set(db.scalars(select(Planet.name)).all())
        for name, row in best_rows.items():
            if name in existing_names:
                continue
            db.add(
                Planet(
                    name=name,
                    radius_earth=_fl(row.get("pl_rade")),
                    mass_earth=_fl(row.get("pl_masse")),
                    orbital_period_days=_fl(row.get("pl_orbper")),
                    equilibrium_temp_k=_fl(row.get("pl_eqt")),
                    stellar_flux=_fl(row.get("pl_insol")),
                    source="NASA reference snapshot",
                    payload_json=json.dumps(row, default=str),
                )
            )
            count += 1
            if max_rows and count >= max_rows:
                break
        if count:
            db.commit()
    return count
