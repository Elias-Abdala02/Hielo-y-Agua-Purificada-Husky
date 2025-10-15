# core/inventory.py
from __future__ import annotations

from datetime import datetime, date
from decimal import Decimal
from typing import Dict, Any, List

from sqlalchemy import select

from .db import session_scope
from . import models


def add_entry(entry: Dict[str, Any]) -> Dict[str, Any] | None:
    return _add_record({**entry, "kind": "entry"})


def add_exit(entry: Dict[str, Any]) -> Dict[str, Any] | None:
    return _add_record({**entry, "kind": "exit"})


def _add_record(record: Dict[str, Any]) -> Dict[str, Any] | None:
    kind = (record.get("kind") or "entry").lower()
    if kind not in {"entry", "exit"}:
        kind = "entry"
    product_name = record.get("product_name") or record.get("product_id")
    if not product_name:
        return None
    try:
        quantity = Decimal(str(record.get("quantity", 0)))
    except Exception:
        return None
    if quantity <= 0:
        return None

    with session_scope() as session:
        entry = models.InventoryEntry(
            created_at=record.get("created_at") or datetime.utcnow(),
            kind=kind,
            product_id=record.get("product_id"),
            product_name=str(product_name),
            quantity=quantity,
            source=record.get("source"),
            unit_cost=_safe_decimal(record.get("unit_cost")),
            total_cost=_safe_decimal(record.get("total_cost")),
            notes=record.get("notes") or (record.get("reason") if kind == "exit" else None),
            meta=record.get("meta"),
        )
        session.add(entry)
        session.flush()
        return serialize_entry(entry)


def delete_entry(entry_id: int) -> bool:
    with session_scope() as session:
        entry = session.get(models.InventoryEntry, entry_id)
        if not entry:
            return False
        session.delete(entry)
        return True


def get_recent_entries(limit: int = 3) -> List[Dict[str, Any]]:
    with session_scope() as session:
        entries = (
            session.scalars(
                select(models.InventoryEntry).order_by(models.InventoryEntry.created_at.desc()).limit(limit)
            ).all()
        )
        return [serialize_entry(e) for e in entries]


def get_movements() -> List[Dict[str, Any]]:
    with session_scope() as session:
        entries = session.scalars(select(models.InventoryEntry)).all()
        return [serialize_entry(e) for e in entries]


def get_product_totals(reference_day: date | None = None) -> List[Dict[str, Any]]:
    reference_day = reference_day or datetime.utcnow().date()
    movements = get_movements()
    stats: Dict[str, Dict[str, Any]] = {}
    for entry in movements:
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
        created = entry.get("created_at")
        created_date = datetime.fromisoformat(created).date() if created else None
        if entry.get("kind") == "exit":
            info["total"] -= qty
            if created_date == reference_day:
                info["today_out"] += qty
        else:
            info["total"] += qty
            if created_date == reference_day:
                info["today_in"] += qty
        info["product_name"] = name
    return list(stats.values())


def serialize_entry(entry: models.InventoryEntry) -> Dict[str, Any]:
    return {
        "id": entry.id,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
        "kind": entry.kind,
        "product_id": entry.product_id,
        "product_name": entry.product_name,
        "quantity": float(entry.quantity),
        "source": entry.source,
        "unit_cost": float(entry.unit_cost) if entry.unit_cost is not None else None,
        "total_cost": float(entry.total_cost) if entry.total_cost is not None else None,
        "notes": entry.notes,
        "meta": entry.meta,
    }


def _safe_decimal(value):
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None

