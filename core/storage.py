from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List

from sqlalchemy import delete, select

from .bootstrap import DEFAULT_TIME_STEP, TIME_STEP_KEY
from .db import session_scope
from .models import (
    AppSetting,
    PriceTier,
    Product,
    ShippingConfig,
    ShippingMinimum,
)


def load_pricing() -> Dict[str, Any]:
    with session_scope() as session:
        products = session.scalars(select(Product)).all()
        result_products: List[Dict[str, Any]] = []
        for product in products:
            result_products.append(
                {
                    "id": product.id,
                    "name": product.name,
                    "enabled": bool(product.enabled),
                    "tiers": [
                        [tier.min_qty, tier.max_qty, float(tier.price)]
                        for tier in sorted(product.price_tiers, key=lambda t: t.min_qty)
                    ],
                }
            )

        shipping = session.scalar(select(ShippingConfig))
        shipping_dict = {
            "flat_rate": float(shipping.flat_rate) if shipping else 0.0,
            "flat_until_km": float(shipping.flat_until_km) if shipping else 0.0,
            "extra_per_km": float(shipping.extra_per_km) if shipping else 0.0,
            "min_for_delivery": {},
        }

        minimums = session.scalars(select(ShippingMinimum)).all()
        for minimum in minimums:
            shipping_dict["min_for_delivery"][minimum.product_id] = minimum.min_qty

        time_setting = session.get(AppSetting, TIME_STEP_KEY)
        time_step = int(time_setting.value) if time_setting else DEFAULT_TIME_STEP

    return {
        "products": result_products,
        "shipping": shipping_dict,
        "time_step_min": time_step,
        "version": 1,
    }


def save_pricing(data: Dict[str, Any]) -> None:
    data = dict(data or {})
    products_data = data.get("products", [])
    shipping_data = data.get("shipping", {})
    time_step = int(data.get("time_step_min") or shipping_data.get("time_step_min") or DEFAULT_TIME_STEP)

    with session_scope() as session:
        existing_products = {p.id: p for p in session.scalars(select(Product)).all()}
        seen_ids = set()
        for prod in products_data:
            pid = str(prod.get("id") or "").strip()
            if not pid:
                continue
            name = str(prod.get("name") or pid)
            enabled = bool(prod.get("enabled", True))
            product = existing_products.get(pid)
            if product is None:
                product = Product(id=pid)
                session.add(product)
            product.name = name
            product.enabled = enabled
            seen_ids.add(pid)

            session.execute(delete(PriceTier).where(PriceTier.product_id == pid))
            for tier in prod.get("tiers", []):
                try:
                    lo, hi, price = int(tier[0]), int(tier[1]), Decimal(str(tier[2]))
                except Exception:
                    continue
                session.add(
                    PriceTier(
                        product_id=pid,
                        min_qty=lo,
                        max_qty=hi,
                        price=price,
                    )
                )

        for pid, product in existing_products.items():
            if pid not in seen_ids:
                session.delete(product)

        config = session.scalar(select(ShippingConfig))
        if config is None:
            config = ShippingConfig(
                flat_rate=Decimal("0"),
                flat_until_km=Decimal("0"),
                extra_per_km=Decimal("0"),
            )
            session.add(config)
        config.flat_rate = Decimal(str(shipping_data.get("flat_rate", 0)))
        config.flat_until_km = Decimal(str(shipping_data.get("flat_until_km", 0)))
        config.extra_per_km = Decimal(str(shipping_data.get("extra_per_km", 0)))

        session.execute(delete(ShippingMinimum))
        min_for_delivery = shipping_data.get("min_for_delivery", {})
        for pid, min_qty in min_for_delivery.items():
            try:
                qty = int(min_qty)
            except Exception:
                qty = 0
            session.add(
                ShippingMinimum(
                    product_id=str(pid),
                    min_qty=qty,
                )
            )

        setting = session.get(AppSetting, TIME_STEP_KEY)
        if setting is None:
            session.add(AppSetting(key=TIME_STEP_KEY, value=str(time_step)))
        else:
            setting.value = str(time_step)


def get_time_step_minutes() -> int:
    with session_scope() as session:
        setting = session.get(AppSetting, TIME_STEP_KEY)
        return int(setting.value) if setting else DEFAULT_TIME_STEP
