# core/storage.py
from __future__ import annotations
import json, os, tempfile, shutil
from typing import Dict, Any, List

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")
CONFIG_PATH = os.path.join(CONFIG_DIR, "pricing.json")

DEFAULTS: Dict[str, Any] = {
    "products": [
        {
            "id": "bolsas_5kg",
            "name": "Bolsas 5 kg",
            "enabled": True,
            "tiers": [[1,5,25.0],[6,24,22.0],[25,49,20.0],[50,99,18.0],[100,10**9,16.0]],
        },
        {
            "id": "bolsones",
            "name": "Bolsones",
            "enabled": True,
            "tiers": [[1,5,70.0],[6,10,63.0],[11,19,57.0],[20,10**9,52.0]],
        },
    ],
    "shipping": {
        "flat_rate": 20.0,
        "flat_until_km": 3.0,
        "extra_per_km": 10.0,
        "min_for_delivery": { "bolsas_5kg": 10, "bolsones": 3 }
    },
    "time_step_min": 15,
    "version": 1
}

def _ensure_dir():
    os.makedirs(CONFIG_DIR, exist_ok=True)

def _validate(data: Dict[str, Any]) -> Dict[str, Any]:
    # Validación mínima y saneo
    d = dict(DEFAULTS)  # base
    d.update({k: v for k, v in data.items() if k in DEFAULTS})

    # productos
    prods: List[Dict[str, Any]] = []
    seen_ids = set()
    for p in d["products"]:
        pid = str(p.get("id") or "").strip() or None
        name = str(p.get("name") or "").strip() or None
        if not pid or not name or pid in seen_ids:  # ignora inválidos/duplicados
            continue
        seen_ids.add(pid)
        tiers = []
        for t in p.get("tiers", []):
            try:
                lo, hi, price = int(t[0]), int(t[1]), float(t[2])
                if lo <= 0 or hi < lo or price < 0: continue
                tiers.append([lo, hi, price])
            except Exception:
                continue
        tiers.sort(key=lambda r: r[0])
        prods.append({
            "id": pid, "name": name, "enabled": bool(p.get("enabled", True)),
            "tiers": tiers or [[1,10**9,0.0]],
        })
    d["products"] = prods or DEFAULTS["products"]

    # shipping
    s = d.get("shipping", {})
    try: d["shipping"]["flat_rate"] = max(0.0, float(s.get("flat_rate", 20.0)))
    except: d["shipping"]["flat_rate"] = 20.0
    try: d["shipping"]["flat_until_km"] = max(0.0, float(s.get("flat_until_km", 3.0)))
    except: d["shipping"]["flat_until_km"] = 3.0
    try: d["shipping"]["extra_per_km"] = max(0.0, float(s.get("extra_per_km", 10.0)))
    except: d["shipping"]["extra_per_km"] = 10.0
    mfd = s.get("min_for_delivery", {})
    d["shipping"]["min_for_delivery"] = {str(k): int(v) for k, v in mfd.items() if str(k)}

    # step minutos
    try: d["time_step_min"] = max(1, int(d.get("time_step_min", 15)))
    except: d["time_step_min"] = 15

    return d

def load_pricing() -> Dict[str, Any]:
    _ensure_dir()
    if not os.path.exists(CONFIG_PATH):
        save_pricing(DEFAULTS)
        return dict(DEFAULTS)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return _validate(data)
    except Exception:
        # si está corrupto, respalda y regresa defaults
        try:
            shutil.copyfile(CONFIG_PATH, CONFIG_PATH + ".bak")
        except Exception:
            pass
        save_pricing(DEFAULTS)
        return dict(DEFAULTS)

def save_pricing(data: Dict[str, Any]) -> None:
    _ensure_dir()
    valid = _validate(data)
    tmp_fd, tmp_path = tempfile.mkstemp(prefix="pricing_", suffix=".json", dir=CONFIG_DIR)
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
            json.dump(valid, f, indent=2, ensure_ascii=False)
        shutil.move(tmp_path, CONFIG_PATH)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
