from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional


_FILENAME = "quick_login.json"


def _store_dir() -> Path:
    base = Path.home() / ".husky"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _store_path() -> Path:
    return _store_dir() / _FILENAME


def load_quick_login() -> Optional[Dict[str, str]]:
    path = _store_path()
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as fh:
            payload = json.load(fh)
        if not isinstance(payload, dict):
            return None
        employee_id = str(payload.get("employee_id") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        if not employee_id:
            return None
        return {"employee_id": employee_id, "name": name}
    except Exception:
        return None


def save_quick_login(employee_id: str, name: str) -> None:
    employee_id = (employee_id or "").strip().upper()
    if not employee_id:
        return
    path = _store_path()
    payload = {"employee_id": employee_id, "name": name or ""}
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh)


def clear_quick_login() -> None:
    path = _store_path()
    try:
        path.unlink(missing_ok=True)
    except Exception:
        pass
