# core/records.py
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Dict, Any, List, Optional

from sqlalchemy import delete, select

from .db import session_scope
from . import models


def _timestamp_id(prefix: str) -> str:
    ts = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    return f"{prefix.upper()}-{ts}"


def add_client(record: Dict[str, Any]) -> Dict[str, Any]:
    record = dict(record or {})
    client_id = record.get("id") or _timestamp_id("CLI")

    with session_scope() as session:
        client = session.get(models.Client, client_id)
        if not client:
            client = models.Client(id=client_id)
            session.add(client)
        client.created_at = _safe_dt(record.get("created_at")) or client.created_at or datetime.utcnow()
        client.updated_at = datetime.utcnow()
        client.nombre = record.get("nombre")
        client.razon_social = record.get("razon_social")
        client.alias = record.get("alias")
        client.tipo = record.get("tipo")
        client.tipo_otro = record.get("tipo_otro")
        client.direccion = record.get("direccion")
        client.colonia = record.get("colonia")
        client.link = record.get("link")
        client.indicaciones = record.get("indicaciones")
        client.telefono = record.get("telefono")
        client.telefono_sec = record.get("telefono_sec")
        client.contacto = record.get("contacto")
        client.medio = record.get("medio")
        client.tiene_nevera = bool(record.get("tiene_nevera"))
        client.capacidad_nevera = record.get("capacidad_nevera")
        client.permitido_favor = bool(record.get("permitido_favor"))
        client.precio_factor = _safe_decimal(record.get("precio_factor", 1.0)) or Decimal("1.0")
        session.flush()
        return serialize_client(client)


def get_clients() -> List[Dict[str, Any]]:
    with session_scope() as session:
        clients = session.scalars(select(models.Client)).all()
        return sorted([serialize_client(c) for c in clients], key=lambda c: (c.get("nombre") or c.get("razon_social") or "").lower())


def add_quote(record: Dict[str, Any]) -> Dict[str, Any]:
    record = dict(record or {})
    quote_id = record.get("id") or _timestamp_id("COT")
    items = record.get("items", [])

    with session_scope() as session:
        quote = session.get(models.Quote, quote_id)
        if not quote:
            quote = models.Quote(id=quote_id)
            session.add(quote)
        quote.created_at = _safe_dt(record.get("created_at")) or quote.created_at or datetime.utcnow()
        quote.updated_at = datetime.utcnow()
        quote.client_id = record.get("client_id")
        quote.client_name = record.get("client")
        quote.client_phone = _serialize_phone(record.get("client_phone"))
        quote.delivery_date = record.get("delivery_date")
        quote.delivery_time = record.get("delivery_time")
        quote.address_input = record.get("address_input")
        quote.address = record.get("address")
        quote.url = record.get("url")
        quote.distance_km = _safe_decimal(record.get("distance_km"))
        quote.shipping_enabled = bool(record.get("shipping_enabled"))
        quote.shipping_cost = _safe_decimal(record.get("shipping_cost"))
        quote.subtotal = _safe_decimal(record.get("subtotal"))
        quote.total = _safe_decimal(record.get("total"))
        quote.pdf_path = record.get("pdf_path")
        quote.meta = record.get("meta")

        session.execute(delete(models.QuoteItem).where(models.QuoteItem.quote_id == quote_id))
        for item in items:
            session.add(
                models.QuoteItem(
                    quote_id=quote_id,
                    product=item.get("product") or "",
                    quantity=int(item.get("quantity", 0)),
                    unit_price=_safe_decimal(item.get("unit_price")) or Decimal("0"),
                    line_total=_safe_decimal(item.get("line_total")) or Decimal("0"),
                )
            )
        session.flush()
        return serialize_quote(quote)


def get_quotes() -> List[Dict[str, Any]]:
    with session_scope() as session:
        quotes = session.scalars(select(models.Quote).order_by(models.Quote.created_at.desc())).all()
        for q in quotes:
            _ = list(q.items)
            _ = list(q.sales)
        return [serialize_quote(q) for q in quotes]


def delete_quote(quote_id: str) -> None:
    if not quote_id:
        return
    with session_scope() as session:
        session.execute(delete(models.Quote).where(models.Quote.id == quote_id))


def add_sale(record: Dict[str, Any]) -> Dict[str, Any]:
    record = dict(record or {})
    sale_id = record.get("id") or _timestamp_id("VEN")
    items = record.get("items", [])

    with session_scope() as session:
        sale = session.get(models.Sale, sale_id)
        if not sale:
            sale = models.Sale(id=sale_id)
            session.add(sale)
        sale.created_at = _safe_dt(record.get("created_at")) or sale.created_at or datetime.utcnow()
        sale.emission = record.get("emission")
        sale.quote_id = record.get("quote_id")
        sale.client_id = record.get("client_id")
        sale.client_name = record.get("client")
        sale.client_phone = _serialize_phone(record.get("client_phone"))
        sale.delivery_date = record.get("delivery_date")
        sale.delivery_time = record.get("delivery_time")
        sale.address_input = record.get("address_input")
        sale.address = record.get("address")
        sale.url = record.get("url")
        sale.distance_km = _safe_decimal(record.get("distance_km"))
        sale.shipping_enabled = bool(record.get("shipping_enabled"))
        sale.shipping_cost = _safe_decimal(record.get("shipping_cost"))
        sale.subtotal = _safe_decimal(record.get("subtotal"))
        sale.total = _safe_decimal(record.get("total"))
        sale.pdf_path = record.get("pdf_path")
        sale.status = record.get("status")
        sale.meta = record.get("meta")

        session.execute(delete(models.SaleItem).where(models.SaleItem.sale_id == sale_id))
        for item in items:
            session.add(
                models.SaleItem(
                    sale_id=sale_id,
                    product=item.get("product") or "",
                    quantity=int(item.get("quantity", 0)),
                    unit_price=_safe_decimal(item.get("unit_price")) or Decimal("0"),
                    line_total=_safe_decimal(item.get("line_total")) or Decimal("0"),
                )
            )

        session.flush()
        return serialize_sale(sale)


def get_sales() -> List[Dict[str, Any]]:
    with session_scope() as session:
        sales = session.scalars(select(models.Sale).order_by(models.Sale.created_at.desc())).all()
        for s in sales:
            _ = list(s.items)
        return [serialize_sale(s) for s in sales]


# --------------------------- serialization helpers ---------------------------
def serialize_client(client: models.Client) -> Dict[str, Any]:
    return {
        "id": client.id,
        "created_at": client.created_at.isoformat() if client.created_at else None,
        "updated_at": client.updated_at.isoformat() if client.updated_at else None,
        "nombre": client.nombre,
        "razon_social": client.razon_social,
        "alias": client.alias,
        "tipo": client.tipo,
        "tipo_otro": client.tipo_otro,
        "direccion": client.direccion,
        "colonia": client.colonia,
        "link": client.link,
        "indicaciones": client.indicaciones,
        "telefono": client.telefono,
        "telefono_sec": client.telefono_sec,
        "contacto": client.contacto,
        "medio": client.medio,
        "tiene_nevera": client.tiene_nevera,
        "capacidad_nevera": client.capacidad_nevera,
        "permitido_favor": client.permitido_favor,
        "precio_factor": float(client.precio_factor) if client.precio_factor is not None else 1.0,
    }


def serialize_quote(quote: models.Quote) -> Dict[str, Any]:
    return {
        "id": quote.id,
        "created_at": quote.created_at.isoformat() if quote.created_at else None,
        "updated_at": quote.updated_at.isoformat() if quote.updated_at else None,
        "client_id": quote.client_id,
        "client": quote.client_name,
        "client_phone": quote.client_phone,
        "delivery_date": quote.delivery_date,
        "delivery_time": quote.delivery_time,
        "address_input": quote.address_input,
        "address": quote.address,
        "url": quote.url,
        "distance_km": float(quote.distance_km) if quote.distance_km is not None else None,
        "shipping_enabled": quote.shipping_enabled,
        "shipping_cost": float(quote.shipping_cost) if quote.shipping_cost is not None else None,
        "subtotal": float(quote.subtotal) if quote.subtotal is not None else None,
        "total": float(quote.total) if quote.total is not None else None,
        "pdf_path": quote.pdf_path,
        "meta": quote.meta,
        "items": [
            {
                "product": item.product,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price),
                "line_total": float(item.line_total),
            }
            for item in sorted(quote.items, key=lambda it: it.id)
        ],
        "sales": [sale.id for sale in quote.sales],
    }


def serialize_sale(sale: models.Sale) -> Dict[str, Any]:
    return {
        "id": sale.id,
        "created_at": sale.created_at.isoformat() if sale.created_at else None,
        "emission": sale.emission,
        "quote_id": sale.quote_id,
        "client_id": sale.client_id,
        "client": sale.client_name,
        "client_phone": sale.client_phone,
        "delivery_date": sale.delivery_date,
        "delivery_time": sale.delivery_time,
        "address_input": sale.address_input,
        "address": sale.address,
        "url": sale.url,
        "distance_km": float(sale.distance_km) if sale.distance_km is not None else None,
        "shipping_enabled": sale.shipping_enabled,
        "shipping_cost": float(sale.shipping_cost) if sale.shipping_cost is not None else None,
        "subtotal": float(sale.subtotal) if sale.subtotal is not None else None,
        "total": float(sale.total) if sale.total is not None else None,
        "pdf_path": sale.pdf_path,
        "status": sale.status,
        "meta": sale.meta,
        "items": [
            {
                "product": item.product,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price),
                "line_total": float(item.line_total),
            }
            for item in sorted(sale.items, key=lambda it: it.id)
        ],
    }


def _safe_dt(value) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value))
    except Exception:
        return None


def _safe_decimal(value) -> Optional[Decimal]:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _serialize_phone(value) -> Optional[str]:
    if isinstance(value, dict):
        label = value.get("label")
        number = value.get("number")
        return f"{label}: {number}" if label and number else number or label
    return str(value) if value else None
