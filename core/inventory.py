from __future__ import annotations

from datetime import datetime, date
from decimal import Decimal
from typing import Any, Dict, List

from sqlalchemy import delete, select

from .db import session_scope
from .models import InventoryEntry, Product


def _parse_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value))
    except Exception:
        return datetime.utcnow()


def _serialize_entry(entry: InventoryEntry) -> Dict[str, Any]:
    product = entry.product
    product_name = product.name if product else entry.product_id
    return {
        "id": entry.id,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
        "kind": entry.kind,
        "product_id": entry.product_id,
        "product_name": product_name,
        "quantity": float(entry.quantity) if entry.quantity is not None else 0.0,
        "source": entry.source,
        "unit_cost": float(entry.unit_cost) if entry.unit_cost is not None else None,
        "total_cost": float(entry.total_cost) if entry.total_cost is not None else None,
        "notes": entry.notes,
    }


def add_entry(entry: Dict[str, Any]) -> Dict[str, Any] | None:
    payload = dict(entry or {})
    kind = str(payload.get("kind") or "entry").lower()
    if kind not in {"entry", "exit"}:
        kind = "entry"

    product_id = str(payload.get("product_id") or "").strip()
    if not product_id:
        return None

    try:
        quantity = Decimal(str(payload.get("quantity", 0)))
    except Exception:
        return None
    if quantity <= 0:
        return None

    source = str(payload.get("source") or "").lower() if kind == "entry" else ""
    unit_cost = payload.get("unit_cost")
    try:
        unit_cost_dec = Decimal(str(unit_cost)) if unit_cost not in (None, "") else None
    except Exception:
        unit_cost_dec = None
    total_cost = unit_cost_dec * quantity if unit_cost_dec is not None else None

    with session_scope() as session:
        product = session.get(Product, product_id)
        if product is None:
            return None
        entry = InventoryEntry(
            created_at=_parse_datetime(payload.get("created_at")),
            kind=kind,
            product_id=product_id,
            quantity=quantity,
            source=source,
            unit_cost=unit_cost_dec,
            total_cost=total_cost,
            notes=payload.get("notes") or payload.get("reason"),
        )
        session.add(entry)
        session.flush()
        return _serialize_entry(entry)


def add_exit(entry: Dict[str, Any]) -> Dict[str, Any] | None:
    payload = dict(entry or {})
    payload["kind"] = "exit"
    reason = str(payload.get("reason") or payload.get("notes") or "").strip()
    if not reason:
        return None
    return add_entry(payload)


def delete_entry(entry_id: int | str) -> bool:
    try:
        entry_id = int(entry_id)
    except Exception:
        return False
    with session_scope() as session:
        deleted = session.execute(delete(InventoryEntry).where(InventoryEntry.id == entry_id))
        return deleted.rowcount > 0


def get_recent_entries(limit: int = 3) -> List[Dict[str, Any]]:
    with session_scope() as session:
        entries = session.scalars(select(InventoryEntry).order_by(InventoryEntry.created_at.desc()).limit(limit)).all()
        return [_serialize_entry(e) for e in entries]


def get_movements() -> List[Dict[str, Any]]:
    with session_scope() as session:
        entries = session.scalars(select(InventoryEntry).order_by(InventoryEntry.created_at.desc())).all()
        return [_serialize_entry(e) for e in entries]


def get_product_totals(reference_day: date | None = None) -> List[Dict[str, Any]]:
    if reference_day is None:
        reference_day = datetime.utcnow().date()

    stats: Dict[str, Dict[str, Any]] = {}
    for entry in get_movements():
        pid = entry.get("product_id") or entry.get("product_name")
        name = entry.get("product_name") or pid
        info = stats.setdefault(
            pid,
            {
                "product_id": pid,
                "product_name": name,
                "total": 0.0,
                "today_in": 0.0,
                "today_out": 0.0,
            },
        )
        qty = float(entry.get("quantity") or 0)
        kind = entry.get("kind")
        created_at = datetime.fromisoformat(entry.get("created_at")) if entry.get("created_at") else None
        created_date = created_at.date() if created_at else None
        if kind == "exit":
            info["total"] -= qty
            if created_date == reference_day:
                info["today_out"] += qty
        else:
            info["total"] += qty
            if created_date == reference_day:
                info["today_in"] += qty
        info["product_name"] = name
    return list(stats.values())
