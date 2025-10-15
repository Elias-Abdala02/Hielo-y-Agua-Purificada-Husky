# core/favor.py
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime
from typing import Dict, Any, List

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")
FAVOR_PATH = os.path.join(CONFIG_DIR, "favor.json")

DEFAULT_DATA: Dict[str, Any] = {"balances": {}}

_cache: Dict[str, Any] | None = None


def _ensure_dir() -> None:
    os.makedirs(CONFIG_DIR, exist_ok=True)


def _normalize(data: Dict[str, Any]) -> Dict[str, Any]:
    balances = {}
    raw_balances = (data or {}).get("balances", {})
    if isinstance(raw_balances, dict):
        for client_id, products in raw_balances.items():
            if not isinstance(products, dict):
                continue
            clean_products = {}
            for product_id, info in products.items():
                if isinstance(info, dict):
                    qty = info.get("quantity", 0)
                    try:
                        qty = float(qty)
                    except (TypeError, ValueError):
                        qty = 0.0
                    meta = info.get("meta") if isinstance(info.get("meta"), dict) else {}
                else:
                    try:
                        qty = float(info)
                    except (TypeError, ValueError):
                        qty = 0.0
                    meta = {}
                clean_products[str(product_id)] = {
                    "quantity": qty,
                    "meta": meta,
                    "updated_at": info.get("updated_at") if isinstance(info, dict) else None,
                }
            balances[str(client_id)] = clean_products
    return {"balances": balances}


def load_favor() -> Dict[str, Any]:
    global _cache
    if _cache is not None:
        return json.loads(json.dumps(_cache))
    _ensure_dir()
    if not os.path.exists(FAVOR_PATH):
        save_favor(DEFAULT_DATA)
        _cache = dict(DEFAULT_DATA)
        return json.loads(json.dumps(_cache))
    try:
        with open(FAVOR_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        _cache = _normalize(data)
    except Exception:
        _cache = dict(DEFAULT_DATA)
    return json.loads(json.dumps(_cache))


def save_favor(data: Dict[str, Any]) -> None:
    global _cache
    _ensure_dir()
    normalized = _normalize(data)
    fd, tmp_path = tempfile.mkstemp(prefix="favor_", suffix=".json", dir=CONFIG_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(normalized, fh, indent=2, ensure_ascii=False)
        os.replace(tmp_path, FAVOR_PATH)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    _cache = dict(normalized)


def _now() -> str:
    return datetime.utcnow().isoformat()


def get_balances() -> Dict[str, Dict[str, Dict[str, Any]]]:
    return load_favor().get("balances", {})


def get_client_balance(client_id: str) -> Dict[str, Dict[str, Any]]:
    balances = get_balances()
    return balances.get(str(client_id), {})


def update_balance(client_id: str, product_id: str, delta: float, *, meta: Dict[str, Any] | None = None) -> None:
    data = load_favor()
    balances = data.setdefault("balances", {})
    client_entry = balances.setdefault(str(client_id), {})
    prod_entry = client_entry.setdefault(str(product_id), {"quantity": 0.0, "meta": {}, "updated_at": None})
    try:
        delta_val = float(delta)
    except (TypeError, ValueError):
        delta_val = 0.0
    try:
        current_qty = float(prod_entry.get("quantity", 0.0))
    except (TypeError, ValueError):
        current_qty = 0.0
    new_qty = max(0.0, current_qty + delta_val)
    prod_entry["quantity"] = new_qty
    if meta:
        merged_meta = dict(prod_entry.get("meta") or {})
        merged_meta.update(meta)
        prod_entry["meta"] = merged_meta
    prod_entry["updated_at"] = _now()
    save_favor(data)


def set_balance(client_id: str, product_id: str, quantity: float, *, meta: Dict[str, Any] | None = None) -> None:
    data = load_favor()
    balances = data.setdefault("balances", {})
    client_entry = balances.setdefault(str(client_id), {})
    prod_entry = client_entry.setdefault(str(product_id), {"quantity": 0.0, "meta": {}, "updated_at": None})
    prod_entry["quantity"] = max(0.0, float(quantity))
    if meta:
        prod_entry["meta"] = meta
    prod_entry["updated_at"] = _now()
    save_favor(data)


def bulk_set(client_id: str, mapping: Dict[str, float]) -> None:
    data = load_favor()
    balances = data.setdefault("balances", {})
    client_entry = {}
    for product_id, qty in mapping.items():
        try:
            qty_val = float(qty)
        except (TypeError, ValueError):
            qty_val = 0.0
        client_entry[str(product_id)] = {"quantity": max(0.0, qty_val), "meta": {}, "updated_at": _now()}
    balances[str(client_id)] = client_entry
    save_favor(data)


def remove_product(client_id: str, product_id: str) -> None:
    data = load_favor()
    balances = data.get("balances", {})
    client_entry = balances.get(str(client_id))
    if not client_entry:
        return
    client_entry.pop(str(product_id), None)
    if not client_entry:
        balances.pop(str(client_id), None)
    save_favor(data)


def clear_client(client_id: str) -> None:
    data = load_favor()
    balances = data.get("balances", {})
    balances.pop(str(client_id), None)
    save_favor(data)


def clients_with_favor() -> List[str]:
    balances = get_balances()
    return [cid for cid, products in balances.items() if any((prod or {}).get("quantity", 0) > 0 for prod in products.values())]


def get_product_label(client_id: str, product_id: str) -> str:
    entry = get_client_balance(client_id).get(str(product_id), {})
    meta = entry.get("meta") if isinstance(entry, dict) else {}
    if isinstance(meta, dict):
        label = meta.get("product_name")
        if label:
            return str(label)
    return str(product_id)
