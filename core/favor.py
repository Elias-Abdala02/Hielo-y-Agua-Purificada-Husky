# core/favor.py
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Dict, Any, List

from sqlalchemy import delete, select

from .db import session_scope
from . import models


def get_balances() -> Dict[str, Dict[str, Dict[str, Any]]]:
    with session_scope() as session:
        balances = session.scalars(select(models.FavorBalance)).all()
        grouped: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for balance in balances:
            grouped.setdefault(balance.client_id, {})
            grouped[balance.client_id][balance.product_id] = {
                "quantity": float(balance.quantity),
                "updated_at": balance.updated_at.isoformat() if balance.updated_at else None,
                "meta": balance.meta or {},
            }
        return grouped


def get_client_balance(client_id: str) -> Dict[str, Dict[str, Any]]:
    if not client_id:
        return {}
    with session_scope() as session:
        balances = session.scalars(
            select(models.FavorBalance).where(models.FavorBalance.client_id == client_id)
        ).all()
        return {
            bal.product_id: {
                "quantity": float(bal.quantity),
                "updated_at": bal.updated_at.isoformat() if bal.updated_at else None,
                "meta": bal.meta or {},
            }
            for bal in balances
        }


def update_balance(client_id: str, product_id: str, delta: float, *, meta: Dict[str, Any] | None = None) -> None:
    if not client_id or not product_id:
        return
    with session_scope() as session:
        balance = (
            session.query(models.FavorBalance)
            .filter(
                models.FavorBalance.client_id == client_id,
                models.FavorBalance.product_id == product_id,
            )
            .one_or_none()
        )
        if not balance:
            balance = models.FavorBalance(
                client_id=client_id,
                product_id=product_id,
                quantity=Decimal("0"),
            )
            session.add(balance)
        try:
            delta_val = Decimal(str(delta))
        except Exception:
            delta_val = Decimal("0")
        balance.quantity = max(Decimal("0"), balance.quantity + delta_val)
        if meta:
            merged = dict(balance.meta or {})
            merged.update(meta)
            balance.meta = merged
        balance.updated_at = datetime.utcnow()


def set_balance(client_id: str, product_id: str, quantity: float, *, meta: Dict[str, Any] | None = None) -> None:
    if not client_id or not product_id:
        return
    with session_scope() as session:
        balance = (
            session.query(models.FavorBalance)
            .filter(
                models.FavorBalance.client_id == client_id,
                models.FavorBalance.product_id == product_id,
            )
            .one_or_none()
        )
        if not balance:
            balance = models.FavorBalance(
                client_id=client_id,
                product_id=product_id,
            )
            session.add(balance)
        try:
            qty_val = Decimal(str(quantity))
        except Exception:
            qty_val = Decimal("0")
        balance.quantity = max(Decimal("0"), qty_val)
        if meta:
            balance.meta = meta
        balance.updated_at = datetime.utcnow()


def bulk_set(client_id: str, mapping: Dict[str, float]) -> None:
    if not client_id:
        return
    with session_scope() as session:
        session.execute(
            delete(models.FavorBalance).where(models.FavorBalance.client_id == client_id)
        )
        for product_id, qty in mapping.items():
            try:
                qty_val = Decimal(str(qty))
            except Exception:
                qty_val = Decimal("0")
            session.add(
                models.FavorBalance(
                    client_id=client_id,
                    product_id=product_id,
                    quantity=max(Decimal("0"), qty_val),
                    updated_at=datetime.utcnow(),
                )
            )


def remove_product(client_id: str, product_id: str) -> None:
    if not client_id or not product_id:
        return
    with session_scope() as session:
        session.execute(
            delete(models.FavorBalance).where(
                models.FavorBalance.client_id == client_id,
                models.FavorBalance.product_id == product_id,
            )
        )


def clear_client(client_id: str) -> None:
    if not client_id:
        return
    with session_scope() as session:
        session.execute(
            delete(models.FavorBalance).where(models.FavorBalance.client_id == client_id)
        )


def clients_with_favor() -> List[str]:
    with session_scope() as session:
        balances = session.scalars(
            select(models.FavorBalance.client_id).where(models.FavorBalance.quantity > 0)
        ).all()
        return list(dict.fromkeys(balances))

