import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

REGISTRY = Path(__file__).resolve().parents[2] / "models" / "registry.json"
_lock = Lock()


def list_models() -> list:
    if not REGISTRY.exists():
        return []
    try:
        data = json.loads(REGISTRY.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def register(name: str, version: str, kind: str, metrics=None, status: str = "research") -> dict:
    entry = {
        "name": name,
        "version": version,
        "kind": kind,
        "metrics": metrics or {},
        "status": status,
    }
    with _lock:
        rows = list_models()
        rows = [r for r in rows if not (r.get("name") == name and r.get("version") == version)]
        rows.append(entry)
        REGISTRY.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=REGISTRY.parent, delete=False, suffix=".tmp"
        ) as tmp:
            json.dump(rows, tmp, indent=2)
            tmp_path = tmp.name
        os.replace(tmp_path, REGISTRY)
    return entry
