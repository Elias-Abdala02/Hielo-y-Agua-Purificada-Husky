# core/inventory.py
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, date
from typing import Any, Dict, List

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")
INVENTORY_PATH = os.path.join(CONFIG_DIR, "inventory.json")

DEFAULT_INVENTORY: Dict[str, Any] = {
    "entries": [],
}

_cache: Dict[str, Any] | None = None


def _ensure_dir() -> None:
    os.makedirs(CONFIG_DIR, exist_ok=True)


def _now_iso() -> str:
    return datetime.utcnow().isoformat()


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        try:
            return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        except Exception:
            return None


def _is_same_day(value: str | None, target: date) -> bool:
    dt = _parse_datetime(value)
    if not dt:
        return False
    return dt.date() == target


def _normalize_record(record: Dict[str, Any]) -> Dict[str, Any] | None:
    kind = str(record.get("kind") or "entry").lower()
    if kind not in {"entry", "exit"}:
        kind = "entry"

    product_id = str(record.get("product_id") or "").strip()
    product_name = str(record.get("product_name") or "").strip()
    if not product_id:
        return None

    try:
        quantity = abs(int(record.get("quantity", 0)))
    except Exception:
        return None
    if quantity <= 0:
        return None

    source = str(record.get("source") or "").lower()
    if kind == "entry":
        if source not in {"produced", "purchased"}:
            source = "produced"
    else:
        source = ""

    unit_cost_val: float | None = None
    if kind == "entry" and record.get("unit_cost") not in (None, ""):
        try:
            unit_cost_val = max(0.0, float(record.get("unit_cost")))  # type: ignore[arg-type]
        except Exception:
            unit_cost_val = None

    total_cost_val: float | None = None
    if unit_cost_val is not None:
        total_cost_val = round(unit_cost_val * quantity, 2)

    created_at = str(record.get("created_at") or "") or _now_iso()
    entry_id = str(record.get("id") or "") or f"INV-{datetime.utcnow().strftime('%Y%m%d-%H%M%S%f')}"

    reason = str(record.get("reason") or "").strip()
    notes = str(record.get("notes") or "").strip()
    if kind == "exit":
        if not reason:
            reason = notes
        if not reason:
            return None

    normalized = {
        "id": entry_id,
        "created_at": created_at,
        "kind": kind,
        "product_id": product_id,
        "product_name": product_name or product_id,
        "quantity": quantity,
        "source": source or None,
        "unit_cost": unit_cost_val,
        "total_cost": total_cost_val,
        "reason": reason if kind == "exit" else "",
        "notes": notes if kind == "entry" else reason,
    }
    return normalized


def _validate(data: Dict[str, Any]) -> Dict[str, Any]:
    result: Dict[str, Any] = {"entries": []}
    entries = data.get("entries", [])
    if isinstance(entries, list):
        normalized: List[Dict[str, Any]] = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            normalized_entry = _normalize_record(entry)
            if normalized_entry:
                normalized.append(normalized_entry)
        normalized.sort(key=lambda e: e.get("created_at") or "", reverse=True)
        result["entries"] = normalized
    return result


def load_inventory() -> Dict[str, Any]:
    global _cache
    if _cache is not None:
        return json.loads(json.dumps(_cache))
    _ensure_dir()
    if not os.path.exists(INVENTORY_PATH):
        save_inventory(DEFAULT_INVENTORY)
        _cache = dict(DEFAULT_INVENTORY)
        return json.loads(json.dumps(_cache))
    try:
        with open(INVENTORY_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        _cache = _validate(data)
    except Exception:
        _cache = dict(DEFAULT_INVENTORY)
    return json.loads(json.dumps(_cache))


def save_inventory(data: Dict[str, Any]) -> None:
    global _cache
    _ensure_dir()
    valid = _validate(data)
    fd, tmp_path = tempfile.mkstemp(prefix="inventory_", suffix=".json", dir=CONFIG_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(valid, fh, indent=2, ensure_ascii=False)
        os.replace(tmp_path, INVENTORY_PATH)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    _cache = dict(valid)


def _add_record(record: Dict[str, Any]) -> Dict[str, Any] | None:
    data = load_inventory()
    normalized = _normalize_record(record)
    if not normalized:
        return None
    entries: List[Dict[str, Any]] = data.get("entries", [])
    entries.insert(0, normalized)
    data["entries"] = entries[:500]
    save_inventory(data)
    return normalized


def add_entry(entry: Dict[str, Any]) -> Dict[str, Any] | None:
    payload = dict(entry)
    payload["kind"] = "entry"
    return _add_record(payload)


def add_exit(entry: Dict[str, Any]) -> Dict[str, Any] | None:
    payload = dict(entry)
    payload["kind"] = "exit"
    return _add_record(payload)


def delete_entry(entry_id: str) -> bool:
    if not entry_id:
        return False
    data = load_inventory()
    entries: List[Dict[str, Any]] = data.get("entries", [])
    new_entries = [e for e in entries if e.get("id") != entry_id]
    if len(new_entries) == len(entries):
        return False
    data["entries"] = new_entries
    save_inventory(data)
    return True


def get_recent_entries(limit: int = 3) -> List[Dict[str, Any]]:
    entries = load_inventory().get("entries", [])
    return entries[:max(0, limit)]


def get_movements() -> List[Dict[str, Any]]:
    return load_inventory().get("entries", [])


def get_product_totals(reference_day: date | None = None) -> List[Dict[str, Any]]:
    if reference_day is None:
        reference_day = datetime.now().date()
    stats: Dict[str, Dict[str, Any]] = {}
    for record in get_movements():
        pid = record.get("product_id")
        if not pid:
            continue
        info = stats.setdefault(
            pid,
            {
                "product_id": pid,
                "product_name": record.get("product_name") or pid,
                "total": 0,
                "today_in": 0,
                "today_out": 0,
            },
        )
        qty = int(record.get("quantity") or 0)
        kind = record.get("kind") or "entry"
        if kind == "exit":
            info["total"] -= qty
            if _is_same_day(record.get("created_at"), reference_day):
                info["today_out"] += qty
        else:
            info["total"] += qty
            if _is_same_day(record.get("created_at"), reference_day):
                info["today_in"] += qty
        if record.get("product_name"):
            info["product_name"] = record.get("product_name")
    return list(stats.values())
