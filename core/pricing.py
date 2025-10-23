from __future__ import annotations

import math
from typing import Dict, Any, List, Optional

from core.storage import get_time_step_minutes, load_pricing

_config: Dict[str, Any] | None = None

def refresh_config(new_conf: Dict[str, Any] | None = None):
    """Permite recargar la configuración después de guardar desde la UI."""
    global _config
    _config = new_conf


def _config_data() -> Dict[str, Any]:
    global _config
    if _config is None:
        _config = load_pricing()
    return _config


# ---- Getters ----

def get_products() -> List[Dict[str, Any]]:
    data = _config_data()
    return [p for p in data["products"] if p.get("enabled", True)]


def get_product_by_name(name: str) -> Optional[Dict[str, Any]]:
    for p in get_products():
        if p["name"] == name:
            return p
    return None


def get_shipping_rules() -> Dict[str, Any]:
    data = _config_data()
    return dict(data["shipping"])


def get_time_step() -> int:
    return get_time_step_minutes()


# ---- Lógica de precios / envío ----

def precio_unitario(producto: str, cantidad: int) -> float:
    p = get_product_by_name(producto)
    if not p:
        return 0.0
    for lo, hi, price in p["tiers"]:
        if lo <= cantidad <= hi:
            return float(price)
    return float(p["tiers"][-1][2])


def elegible_envio(producto: str, cantidad: int) -> bool:
    p = get_product_by_name(producto)
    if not p:
        return False
    pid = p["id"]
    data = _config_data()
    min_map = data["shipping"].get("min_for_delivery", {})
    min_req = int(min_map.get(pid, 0))
    return cantidad >= min_req


def costo_envio(dist_km: float) -> float:
    data = _config_data()
    s = data["shipping"]
    flat = float(s["flat_rate"])
    until = float(s["flat_until_km"])
    extra = float(s["extra_per_km"])
    if dist_km <= 0:
        return 0.0
    if dist_km <= until:
        return flat
    extra_km = math.ceil(dist_km - until)
    return flat + extra_km * extra
