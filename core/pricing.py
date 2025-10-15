# core/pricing.py
from __future__ import annotations

import math
from typing import Dict, Any, List, Optional

from .storage import load_pricing, save_pricing as _save_pricing


def _current_config() -> Dict[str, Any]:
    return load_pricing()


def refresh_config(new_conf: Dict[str, Any] | None = None) -> Dict[str, Any]:
    if new_conf is not None:
        _save_pricing(new_conf)
        return new_conf
    return load_pricing()


def get_products() -> List[Dict[str, Any]]:
    return [p for p in _current_config()["products"] if p.get("enabled", True)]


def get_product_by_name(name: str) -> Optional[Dict[str, Any]]:
    for p in get_products():
        if p["name"] == name:
            return p
    return None


def get_shipping_rules() -> Dict[str, Any]:
    return dict(_current_config()["shipping"])


def get_time_step_minutes() -> int:
    return int(_current_config().get("time_step_min", 15))


def save_pricing(data: Dict[str, Any]) -> None:
    _save_pricing(data)


def precio_unitario(producto: str, cantidad: int) -> float:
    p = get_product_by_name(producto)
    if not p:
        return 0.0
    for lo, hi, price in p["tiers"]:
        if lo <= cantidad <= hi:
            return float(price)
    return float(p["tiers"][-1][2])


def elegible_envio(producto: str, cantidad: int) -> bool:
    config = _current_config()
    for p in config["products"]:
        if p["name"] == producto or p["id"] == producto:
            pid = p["id"]
            min_map = config["shipping"].get("min_for_delivery", {})
            min_req = int(min_map.get(pid, 0))
            return cantidad >= min_req
    return False


def costo_envio(dist_km: float) -> float:
    s = _current_config()["shipping"]
    flat = float(s["flat_rate"])
    until = float(s["flat_until_km"])
    extra = float(s["extra_per_km"])
    if dist_km <= 0:
        return 0.0
    if dist_km <= until:
        return flat
    extra_km = math.ceil(dist_km - until)
    return flat + extra_km * extra

