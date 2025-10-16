# core/bootstrap.py
from __future__ import annotations

import json
import os
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select, func, delete

from .db import Base, engine, session_scope
from . import models

DEFAULT_PRODUCTS = [
    {
        "id": "bolsas_5kg",
        "name": "Bolsas 5 kg",
        "enabled": True,
        "tiers": [
            (1, 5, 25.0),
            (6, 24, 22.0),
            (25, 49, 20.0),
            (50, 99, 18.0),
            (100, 200, 16.0),
        ],
        "min_for_delivery": 10,
    },
    {
        "id": "bolsones",
        "name": "Bolsones",
        "enabled": True,
        "tiers": [
            (1, 5, 70.0),
            (6, 10, 63.0),
            (11, 19, 57.0),
            (20, 100, 52.0),
        ],
        "min_for_delivery": 3,
    },
    {
        "id": "prod_1",
        "name": "Garrafones",
        "enabled": True,
        "tiers": [
            (1, 10**9, 10.0),
        ],
        "min_for_delivery": 5,
    },
]


def ensure_schema():
    """Create database schema if not present."""
    Base.metadata.create_all(bind=engine)
    seed_defaults()
    if os.environ.get("HUSKY_IMPORT_JSON") == "1":
        migrate_from_json()


def seed_defaults():
    with session_scope() as session:
        # Products
        products_count = session.scalar(select(func.count()).select_from(models.Product))
        if not products_count:
            shipping_cfg = models.ShippingConfig(
                flat_rate=Decimal("20"),
                flat_until_km=Decimal("3"),
                extra_per_km=Decimal("10"),
            )
            session.add(shipping_cfg)
            session.flush()

            for product in DEFAULT_PRODUCTS:
                p = models.Product(
                    id=product["id"],
                    name=product["name"],
                    enabled=product.get("enabled", True),
                )
                session.add(p)
                session.flush()
                for lo, hi, price in product["tiers"]:
                    session.add(
                        models.PriceTier(
                            product_id=p.id,
                            min_qty=lo,
                            max_qty=hi,
                            price=Decimal(str(price)),
                        )
                    )
                session.add(
                    models.ShippingMinimum(
                        product_id=p.id,
                        min_qty=int(product.get("min_for_delivery", 0)),
                    )
                )

        # Company defaults
        if not session.scalar(select(models.Company).limit(1)):
            session.add(
                models.Company(
                    name="Hielo y Agua Purificada Husky",
                    address="",
                    phones=[
                        {"label": "Principal", "number": "", "include": True},
                    ],
                    emails=[
                        {"label": "Contacto", "email": "", "include": True},
                    ],
                    notes="",
                    custom_fields=[],
                )
            )


def migrate_from_json(base_path: str | None = None):
    """Optional migration helper: load existing JSON files into PostgreSQL."""
    base = base_path or os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")

    def load_json(filename: str):
        path = os.path.join(base, filename)
        if not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)

    history = load_json("history.json") or {}
    pricing = load_json("pricing.json")
    company = load_json("company.json")
    inventory = load_json("inventory.json")
    favor = load_json("favor.json")

    with session_scope() as session:
        # Products/pricing (only if empty)
        if pricing:
            session.query(models.PriceTier).delete()
            session.query(models.ShippingMinimum).delete()
            session.query(models.Product).delete()
            session.flush()

            for product in pricing.get("products", []):
                pid = product.get("id")
                if not pid:
                    continue
                session.add(
                    models.Product(
                        id=pid,
                        name=product.get("name") or pid,
                        enabled=bool(product.get("enabled", True)),
                    )
                )
                session.flush()
                for tier in product.get("tiers", []):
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
            ship = pricing.get("shipping", {})
            session.query(models.ShippingConfig).delete()
            session.flush()
            session.add(
                models.ShippingConfig(
                    flat_rate=Decimal(str(ship.get("flat_rate", 0))),
                    flat_until_km=Decimal(str(ship.get("flat_until_km", 0))),
                    extra_per_km=Decimal(str(ship.get("extra_per_km", 0))),
                )
            )
            session.query(models.ShippingMinimum).delete()
            session.flush()
            min_for_delivery = ship.get("min_for_delivery", {})
            for pid, value in min_for_delivery.items():
                session.add(
                    models.ShippingMinimum(
                        product_id=pid,
                        min_qty=int(value),
                    )
                )
            if "time_step_min" in pricing:
                session.merge(
                    models.AppSetting(
                        key="time_step_min",
                        value=int(pricing.get("time_step_min", 15)),
                    )
                )

        if company:
            session.query(models.Company).delete()
            session.flush()
            session.add(
                models.Company(
                    name=company.get("name") or "Hielo Husky",
                    address=company.get("address"),
                    notes=company.get("notes"),
                    phones=company.get("phones"),
                    emails=company.get("emails"),
                    custom_fields=company.get("custom_fields"),
                )
            )

        # Clients, quotes, sales
        session.execute(delete(models.SaleItem))
        session.execute(delete(models.Sale))
        session.execute(delete(models.QuoteItem))
        session.execute(delete(models.Quote))
        session.execute(delete(models.Client))
        session.flush()

        for client in history.get("clients", []):
            cid = client.get("id") or f"CLI-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
            session.add(
                models.Client(
                    id=cid,
                    created_at=_safe_dt(client.get("created_at")),
                    updated_at=_safe_dt(client.get("updated_at")) or datetime.utcnow(),
                    nombre=client.get("nombre"),
                    razon_social=client.get("razon_social"),
                    alias=client.get("alias"),
                    tipo=client.get("tipo"),
                    tipo_otro=client.get("tipo_otro"),
                    direccion=client.get("direccion"),
                    colonia=client.get("colonia"),
                    link=client.get("link"),
                    indicaciones=client.get("indicaciones"),
                    telefono=client.get("telefono"),
                    telefono_sec=client.get("telefono_sec"),
                    contacto=client.get("contacto"),
                    medio=client.get("medio"),
                    tiene_nevera=bool(client.get("tiene_nevera")),
                    capacidad_nevera=client.get("capacidad_nevera"),
                    permitido_favor=bool(client.get("permitido_favor")),
                    precio_factor=Decimal(str(client.get("precio_factor", 1.0))),
                )
            )

        for quote in history.get("quotes", []):
            qid = quote.get("id")
            if not qid:
                continue
            session.add(
                models.Quote(
                    id=qid,
                    created_at=_safe_dt(quote.get("created_at")) or datetime.utcnow(),
                    updated_at=_safe_dt(quote.get("updated_at")),
                    client_id=quote.get("client_id"),
                    client_name=quote.get("client"),
                    client_phone=_serialize_phone(quote.get("client_phone")),
                    delivery_date=quote.get("delivery_date"),
                    delivery_time=quote.get("delivery_time"),
                    address_input=quote.get("address_input"),
                    address=quote.get("address"),
                    url=quote.get("url"),
                    distance_km=_safe_decimal(quote.get("distance_km")),
                    shipping_enabled=bool(quote.get("shipping_enabled")),
                    shipping_cost=_safe_decimal(quote.get("shipping_cost")),
                    subtotal=_safe_decimal(quote.get("subtotal")),
                    total=_safe_decimal(quote.get("total")),
                    pdf_path=quote.get("pdf_path"),
                )
            )
            session.flush()
            for item in quote.get("items", []):
                session.add(
                    models.QuoteItem(
                        quote_id=qid,
                        product=item.get("product") or "",
                        quantity=int(item.get("quantity", 0)),
                        unit_price=_safe_decimal(item.get("unit_price")) or Decimal("0"),
                        line_total=_safe_decimal(item.get("line_total")) or Decimal("0"),
                    )
                )

        for sale in history.get("sales", []):
            sid = sale.get("id")
            if not sid:
                continue
            session.add(
                models.Sale(
                    id=sid,
                    created_at=_safe_dt(sale.get("created_at")) or datetime.utcnow(),
                    emission=sale.get("emission"),
                    quote_id=sale.get("quote_id"),
                    client_id=sale.get("client_id"),
                    client_name=sale.get("client"),
                    client_phone=_serialize_phone(sale.get("client_phone")),
                    delivery_date=sale.get("delivery_date"),
                    delivery_time=sale.get("delivery_time"),
                    address_input=sale.get("address_input"),
                    address=sale.get("address"),
                    url=sale.get("url"),
                    distance_km=_safe_decimal(sale.get("distance_km")),
                    shipping_enabled=bool(sale.get("shipping_enabled")),
                    shipping_cost=_safe_decimal(sale.get("shipping_cost")),
                    subtotal=_safe_decimal(sale.get("subtotal")),
                    total=_safe_decimal(sale.get("total")),
                    pdf_path=sale.get("pdf_path"),
                )
            )
            session.flush()
            for item in sale.get("items", []):
                session.add(
                    models.SaleItem(
                        sale_id=sid,
                        product=item.get("product") or "",
                        quantity=int(item.get("quantity", 0)),
                        unit_price=_safe_decimal(item.get("unit_price")) or Decimal("0"),
                        line_total=_safe_decimal(item.get("line_total")) or Decimal("0"),
                    )
                )

        if favor:
            session.execute("DELETE FROM favor_balances")
            for cid, products in favor.get("balances", {}).items():
                for pid, info in products.items():
                    qty = _safe_decimal((info or {}).get("quantity")) or Decimal("0")
                    session.add(
                        models.FavorBalance(
                            client_id=cid,
                            product_id=pid,
                            quantity=qty,
                            updated_at=_safe_dt((info or {}).get("updated_at")) or datetime.utcnow(),
                            meta=(info or {}).get("meta"),
                        )
                    )

        if inventory:
            session.execute("DELETE FROM inventory_entries")
            for entry in inventory.get("entries", []):
                session.add(
                    models.InventoryEntry(
                        created_at=_safe_dt(entry.get("created_at")) or datetime.utcnow(),
                        kind=entry.get("kind") or "entry",
                        product_id=entry.get("product_id"),
                        product_name=entry.get("product_name") or entry.get("product_id") or "Producto",
                        quantity=_safe_decimal(entry.get("quantity")) or Decimal("0"),
                        source=entry.get("source"),
                        unit_cost=_safe_decimal(entry.get("unit_cost")),
                        total_cost=_safe_decimal(entry.get("total_cost")),
                        notes=entry.get("notes"),
                        meta=entry.get("meta"),
                    )
                )


def _safe_dt(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except Exception:
        return None


def _safe_decimal(value):
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _serialize_phone(value):
    if isinstance(value, dict):
        label = value.get("label")
        number = value.get("number")
        return f"{label}: {number}" if label and number else number or label
    return str(value) if value else None
