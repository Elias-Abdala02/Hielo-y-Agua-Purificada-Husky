from __future__ import annotations

from datetime import datetime, date
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .db import session_scope
from .models import Client, Quote, QuoteItem, Sale, SaleItem


def _parse_datetime(value: Any) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value))
    except Exception:
        return None


def _parse_date(value: Any) -> Optional[date]:
    if not value:
        return None
    if isinstance(value, date):
        return value
    try:
        return datetime.fromisoformat(str(value)).date()
    except Exception:
        return None


def _decimal(value: Any) -> Optional[Decimal]:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _serialize_client(client: Client) -> Dict[str, Any]:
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


def _client_display_name(client: Optional[Client]) -> str:
    if not client:
        return "Cliente"
    for attr in ("nombre", "razon_social", "alias"):
        value = getattr(client, attr, None)
        if value:
            return str(value)
    return client.id or "Cliente"


def _client_primary_phone(client: Optional[Client]) -> str:
    if not client:
        return ""
    for attr in ("telefono", "telefono_sec"):
        value = getattr(client, attr, None)
        if value:
            return str(value)
    return ""


def _sanitize_address(raw: Optional[str], url: Optional[str]) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    url = (url or "").strip()
    if url and url in raw:
        return raw.replace(url, "").strip()
    return raw


def _ensure_client(session, current_id: Optional[str], record: Dict[str, Any], now: datetime) -> str:
    client_id = record.get("client_id") or current_id
    if client_id:
        return client_id

    name = str(record.get("client") or record.get("client_name") or "").strip() or "Cliente único"
    phone = record.get("client_phone")
    telefono = str(phone).strip() if isinstance(phone, str) else None

    new_id = f"CLI-{now.strftime('%Y%m%d-%H%M%S')}"
    client = Client(
        id=new_id,
        created_at=now,
        updated_at=now,
        nombre=name,
        telefono=telefono,
        permitido_favor=False,
        precio_factor=Decimal("1.00"),
    )
    session.add(client)
    session.flush()
    return client.id


def _serialize_quote(quote: Quote) -> Dict[str, Any]:
    client = quote.client
    address_clean = _sanitize_address(quote.address_input, quote.url)
    return {
        "id": quote.id,
        "created_at": quote.created_at.isoformat() if quote.created_at else None,
        "updated_at": quote.updated_at.isoformat() if quote.updated_at else None,
        "client_id": quote.client_id,
        "client": _client_display_name(client),
        "client_phone": _client_primary_phone(client),
        "delivery_date": quote.delivery_date.isoformat() if quote.delivery_date else None,
        "delivery_time": quote.delivery_time,
        "address_input": quote.address_input,
        "address": address_clean,
        "url": quote.url,
        "distance_km": float(quote.distance_km) if quote.distance_km is not None else None,
        "shipping_enabled": quote.shipping_enabled,
        "shipping_cost": float(quote.shipping_cost) if quote.shipping_cost is not None else None,
        "subtotal": float(quote.subtotal) if quote.subtotal is not None else None,
        "total": float(quote.total) if quote.total is not None else None,
        "pdf_path": quote.pdf_path,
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


def _serialize_sale(sale: Sale) -> Dict[str, Any]:
    client = sale.client
    address_clean = _sanitize_address(sale.address_input, sale.url)
    return {
        "id": sale.id,
        "created_at": sale.created_at.isoformat() if sale.created_at else None,
        "emission": sale.emission,
        "quote_id": sale.quote_id,
        "client_id": sale.client_id,
        "client": _client_display_name(client),
        "client_phone": _client_primary_phone(client),
        "delivery_date": sale.delivery_date.isoformat() if sale.delivery_date else None,
        "delivery_time": sale.delivery_time,
        "address_input": sale.address_input,
        "address": address_clean,
        "url": sale.url,
        "distance_km": float(sale.distance_km) if sale.distance_km is not None else None,
        "shipping_enabled": sale.shipping_enabled,
        "shipping_cost": float(sale.shipping_cost) if sale.shipping_cost is not None else None,
        "subtotal": float(sale.subtotal) if sale.subtotal is not None else None,
        "total": float(sale.total) if sale.total is not None else None,
        "pdf_path": sale.pdf_path,
        "status": sale.status,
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


def get_clients() -> List[Dict[str, Any]]:
    with session_scope() as session:
        clients = session.scalars(select(Client)).all()
        return sorted([
            _serialize_client(c)
            for c in clients
        ], key=lambda c: (c.get("nombre") or c.get("razon_social") or "").lower())


def add_client(record: Dict[str, Any]) -> Dict[str, Any]:
    record = dict(record or {})
    client_id = record.get("id") or f"CLI-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
    now = datetime.utcnow()

    with session_scope() as session:
        client = session.get(Client, client_id)
        if client is None:
            client = Client(id=client_id, created_at=_parse_datetime(record.get("created_at")) or now)
            session.add(client)
        client.updated_at = now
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
        client.precio_factor = _decimal(record.get("precio_factor")) or Decimal("1.00")
        session.flush()
        return _serialize_client(client)


def get_quotes() -> List[Dict[str, Any]]:
    with session_scope() as session:
        quotes = session.scalars(
            select(Quote)
            .options(
                selectinload(Quote.items),
                selectinload(Quote.sales),
                selectinload(Quote.client),
            )
            .order_by(Quote.created_at.desc())
        ).all()
        return [_serialize_quote(q) for q in quotes]


def add_quote(record: Dict[str, Any]) -> Dict[str, Any]:
    record = dict(record or {})
    quote_id = record.get("id") or f"COT-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
    now = datetime.utcnow()

    with session_scope() as session:
        quote = session.get(Quote, quote_id)
        if quote is None:
            quote = Quote(id=quote_id, created_at=_parse_datetime(record.get("created_at")) or now)
            session.add(quote)
        quote.updated_at = now
        quote.client_id = _ensure_client(session, quote.client_id, record, now)
        quote.delivery_date = _parse_date(record.get("delivery_date"))
        quote.delivery_time = (record.get("delivery_time") or "").strip() or None
        quote.address_input = record.get("address_input")
        quote.url = record.get("url")
        quote.distance_km = _decimal(record.get("distance_km"))
        quote.shipping_enabled = bool(record.get("shipping_enabled"))
        quote.shipping_cost = _decimal(record.get("shipping_cost"))
        quote.subtotal = _decimal(record.get("subtotal"))
        quote.total = _decimal(record.get("total"))
        quote.pdf_path = record.get("pdf_path")

        quote.items.clear()
        for item in record.get("items", []):
            try:
                quantity = int(item.get("quantity", 0))
            except Exception:
                quantity = 0
            quote.items.append(
                QuoteItem(
                    product=item.get("product") or "",
                    quantity=quantity,
                    unit_price=_decimal(item.get("unit_price")) or Decimal("0"),
                    line_total=_decimal(item.get("line_total")) or Decimal("0"),
                )
            )
        session.flush()
        return _serialize_quote(quote)


def delete_quote(quote_id: str) -> None:
    if not quote_id:
        return
    with session_scope() as session:
        quote = session.get(Quote, quote_id)
        if not quote:
            return
        for sale in quote.sales:
            sale.quote_id = None
        session.delete(quote)


def get_sales() -> List[Dict[str, Any]]:
    with session_scope() as session:
        sales = session.scalars(
            select(Sale)
            .options(selectinload(Sale.items), selectinload(Sale.client))
            .order_by(Sale.created_at.desc())
        ).all()
        return [_serialize_sale(s) for s in sales]


def add_sale(record: Dict[str, Any]) -> Dict[str, Any]:
    record = dict(record or {})
    sale_id = record.get("id") or f"VEN-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
    now = datetime.utcnow()

    with session_scope() as session:
        sale = session.get(Sale, sale_id)
        if sale is None:
            sale = Sale(id=sale_id, created_at=_parse_datetime(record.get("created_at")) or now)
            session.add(sale)
        sale.emission = record.get("emission")
        sale.quote_id = record.get("quote_id")

        resolved_client_id = record.get("client_id") or sale.client_id
        if not resolved_client_id and sale.quote_id:
            linked_quote = session.get(Quote, sale.quote_id)
            if linked_quote and linked_quote.client_id:
                resolved_client_id = linked_quote.client_id
        sale.client_id = _ensure_client(session, resolved_client_id, record, now)
        sale.delivery_date = _parse_date(record.get("delivery_date"))
        sale.delivery_time = (record.get("delivery_time") or "").strip() or None
        sale.address_input = record.get("address_input")
        sale.url = record.get("url")
        sale.distance_km = _decimal(record.get("distance_km"))
        sale.shipping_enabled = bool(record.get("shipping_enabled"))
        sale.shipping_cost = _decimal(record.get("shipping_cost"))
        sale.subtotal = _decimal(record.get("subtotal"))
        sale.total = _decimal(record.get("total"))
        sale.pdf_path = record.get("pdf_path")
        sale.status = record.get("status")

        sale.items.clear()
        for item in record.get("items", []):
            try:
                quantity = int(item.get("quantity", 0))
            except Exception:
                quantity = 0
            sale.items.append(
                SaleItem(
                    product=item.get("product") or "",
                    quantity=quantity,
                    unit_price=_decimal(item.get("unit_price")) or Decimal("0"),
                    line_total=_decimal(item.get("line_total")) or Decimal("0"),
                )
            )
        session.flush()
        return _serialize_sale(sale)
