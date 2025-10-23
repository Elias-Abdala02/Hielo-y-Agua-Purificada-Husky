from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List

from sqlalchemy import delete, select

from .db import session_scope
from .models import FavorBalance


def _serialize_balance(balance: FavorBalance) -> Dict[str, Any]:
    return {
        "quantity": float(balance.quantity) if balance.quantity is not None else 0.0,
        "updated_at": balance.updated_at.isoformat() if balance.updated_at else None,
        "product_label": balance.product_label,
    }


def get_balances() -> Dict[str, Dict[str, Dict[str, Any]]]:
    with session_scope() as session:
        balances = session.scalars(select(FavorBalance)).all()
        result: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for balance in balances:
            result.setdefault(balance.client_id, {})[balance.product_id] = _serialize_balance(balance)
        return result


def get_client_balance(client_id: str) -> Dict[str, Dict[str, Any]]:
    if not client_id:
        return {}
    with session_scope() as session:
        balances = session.scalars(select(FavorBalance).where(FavorBalance.client_id == client_id)).all()
        return {bal.product_id: _serialize_balance(bal) for bal in balances}


def update_balance(client_id: str, product_id: str, delta: float, *, meta: Dict[str, Any] | None = None) -> None:
    if not client_id or not product_id:
        return
    with session_scope() as session:
        balance = (
            session.query(FavorBalance)
            .filter(
                FavorBalance.client_id == client_id,
                FavorBalance.product_id == product_id,
            )
            .one_or_none()
        )
        if balance is None:
            balance = FavorBalance(client_id=client_id, product_id=product_id, quantity=Decimal("0"))
            session.add(balance)
        try:
            delta_val = Decimal(str(delta))
        except Exception:
            delta_val = Decimal("0")
        new_qty = balance.quantity + delta_val
        balance.quantity = new_qty if new_qty > 0 else Decimal("0")
        if meta:
            label = meta.get("product_name") or meta.get("product_label")
            if label:
                balance.product_label = label
        if not balance.product_label:
            balance.product_label = product_id
        balance.updated_at = datetime.utcnow()


def set_balance(client_id: str, product_id: str, quantity: float, *, meta: Dict[str, Any] | None = None) -> None:
    if not client_id or not product_id:
        return
    with session_scope() as session:
        balance = (
            session.query(FavorBalance)
            .filter(
                FavorBalance.client_id == client_id,
                FavorBalance.product_id == product_id,
            )
            .one_or_none()
        )
        if balance is None:
            balance = FavorBalance(client_id=client_id, product_id=product_id)
            session.add(balance)
        try:
            qty = Decimal(str(quantity))
        except Exception:
            qty = Decimal("0")
        balance.quantity = qty if qty > 0 else Decimal("0")
        if meta:
            label = meta.get("product_name") or meta.get("product_label")
            if label:
                balance.product_label = label
        if not balance.product_label:
            balance.product_label = product_id
        balance.updated_at = datetime.utcnow()


def bulk_set(client_id: str, mapping: Dict[str, float]) -> None:
    if not client_id:
        return
    with session_scope() as session:
        session.execute(delete(FavorBalance).where(FavorBalance.client_id == client_id))
        for product_id, qty in mapping.items():
            try:
                qty_val = Decimal(str(qty))
            except Exception:
                qty_val = Decimal("0")
            session.add(
                FavorBalance(
                    client_id=client_id,
                    product_id=product_id,
                    quantity=qty_val if qty_val > 0 else Decimal("0"),
                    updated_at=datetime.utcnow(),
                    product_label=product_id,
                )
            )


def remove_product(client_id: str, product_id: str) -> None:
    if not client_id or not product_id:
        return
    with session_scope() as session:
        session.execute(
            delete(FavorBalance)
            .where(FavorBalance.client_id == client_id, FavorBalance.product_id == product_id)
        )


def clear_client(client_id: str) -> None:
    if not client_id:
        return
    with session_scope() as session:
        session.execute(delete(FavorBalance).where(FavorBalance.client_id == client_id))


def clients_with_favor() -> List[str]:
    with session_scope() as session:
        balances = session.scalars(
            select(FavorBalance.client_id)
            .where(FavorBalance.quantity > 0)
        ).all()
        return list(dict.fromkeys(balances))


def get_product_label(client_id: str, product_id: str) -> str:
    entry = get_client_balance(client_id).get(product_id, {})
    if isinstance(entry, dict):
        label = entry.get("product_label")
        if label:
            return label
    return product_id
