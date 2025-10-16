# core/storage.py
from __future__ import annotations

from decimal import Decimal
from typing import Dict, Any, List

from sqlalchemy import delete, select

from .db import session_scope
from . import models


def _pricing_dict(products: List[models.Product], shipping: models.ShippingConfig | None, minimums: List[models.ShippingMinimum], time_step: int) -> Dict[str, Any]:
    min_map = {m.product_id: m.min_qty for m in minimums}
    return {
        "products": [
            {
                "id": p.id,
                "name": p.name,
                "enabled": bool(p.enabled),
                "tiers": [
                    [t.min_qty, t.max_qty, float(t.price)]
                    for t in sorted(p.price_tiers, key=lambda tier: tier.min_qty)
                ]
                or [[1, 10**9, 0.0]],
            }
            for p in products
        ],
        "shipping": {
            "flat_rate": float(shipping.flat_rate) if shipping else 0.0,
            "flat_until_km": float(shipping.flat_until_km) if shipping else 0.0,
            "extra_per_km": float(shipping.extra_per_km) if shipping else 0.0,
            "min_for_delivery": {pid: int(qty) for pid, qty in min_map.items()},
        },
        "time_step_min": time_step,
        "version": 1,
    }


def load_pricing() -> Dict[str, Any]:
    with session_scope() as session:
        products = session.scalars(select(models.Product)).all()
        for product in products:
            _ = list(product.price_tiers)
            _ = list(product.shipping_minimums)
        shipping = session.scalar(select(models.ShippingConfig).order_by(models.ShippingConfig.id.desc()))
        minimums = session.scalars(select(models.ShippingMinimum)).all()
        time_setting = session.get(models.AppSetting, "time_step_min")
        time_step = int(time_setting.value) if time_setting and time_setting.value else 15
        return _pricing_dict(products, shipping, minimums, time_step)


def save_pricing(data: Dict[str, Any]) -> None:
    data = dict(data or {})
    products = data.get("products", [])
    shipping = data.get("shipping", {})
    time_step = int(data.get("time_step_min") or shipping.get("time_step_min") or 15)

    with session_scope() as session:
        session.execute(delete(models.PriceTier))
        session.execute(delete(models.ShippingMinimum))
        session.execute(delete(models.Product))

        for prod in products:
            pid = str(prod.get("id") or "").strip()
            name = str(prod.get("name") or "").strip() or pid
            if not pid:
                continue
            product = models.Product(
                id=pid,
                name=name,
                enabled=bool(prod.get("enabled", True)),
            )
            session.add(product)
            session.flush()
            tiers = prod.get("tiers", [])
            for tier in tiers:
                try:
                    lo, hi, price = int(tier[0]), int(tier[1]), Decimal(str(tier[2]))
                except Exception:
                    continue
                session.add(
                    models.PriceTier(
                        product_id=pid,
                        min_qty=lo,
                        max_qty=hi,
                        price=price,
                    )
                )

        session.execute(delete(models.ShippingConfig))
        ship_cfg = models.ShippingConfig(
            flat_rate=Decimal(str(shipping.get("flat_rate", 0.0))),
            flat_until_km=Decimal(str(shipping.get("flat_until_km", 0.0))),
            extra_per_km=Decimal(str(shipping.get("extra_per_km", 0.0))),
        )
        session.add(ship_cfg)
        session.flush()

        min_for_delivery = shipping.get("min_for_delivery", {}) or {}
        for pid, qty in min_for_delivery.items():
            try:
                qty_val = int(qty)
            except Exception:
                qty_val = 0
            session.add(
                models.ShippingMinimum(
                    product_id=str(pid),
                    min_qty=qty_val,
                )
            )

        session.merge(
            models.AppSetting(
                key="time_step_min",
                value=int(time_step),
            )
        )
