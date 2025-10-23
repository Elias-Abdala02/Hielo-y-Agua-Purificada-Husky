from __future__ import annotations

import secrets
from typing import Any, Dict, List, Optional

from sqlalchemy import select

from .db import session_scope
from .models import Role, User
from .security import hash_password, verify_password, validate_password_strength


def _serialize_role(role: Role) -> Dict[str, Any]:
    return {
        "id": role.id,
        "name": role.name,
        "permissions": {
            "can_dashboard": role.can_dashboard,
            "can_cotizador": role.can_cotizador,
            "can_sales": role.can_sales,
            "can_calendar": role.can_calendar,
            "can_clients": role.can_clients,
            "can_haf": role.can_haf,
            "can_inventory": role.can_inventory,
            "can_prices": role.can_prices,
            "can_company": role.can_company,
        },
        "read_only": role.read_only,
    }


def _serialize_user(user: User) -> Dict[str, Any]:
    role = user.role
    role_data = _serialize_role(role) if role else None
    permissions = role_data["permissions"] if role_data else {key: False for key in [
        "can_dashboard",
        "can_cotizador",
        "can_sales",
        "can_calendar",
        "can_clients",
        "can_haf",
        "can_inventory",
        "can_prices",
        "can_company",
    ]}
    return {
        "id": user.id,
        "employee_id": user.employee_id,
        "name": user.name,
        "must_change_password": user.must_change_password,
        "role": role_data,
        "permissions": permissions,
        "read_only": role.read_only if role else False,
    }


def list_roles() -> List[Dict[str, Any]]:
    with session_scope() as session:
        roles = session.scalars(select(Role)).all()
        return [_serialize_role(r) for r in roles]


def get_user(user_id: int) -> Optional[Dict[str, Any]]:
    with session_scope() as session:
        user = session.get(User, user_id)
        return _serialize_user(user) if user else None


def authenticate(employee_id: str, password: str) -> Optional[Dict[str, Any]]:
    employee_id = (employee_id or "").strip().upper()
    if not employee_id or not password:
        return None
    with session_scope() as session:
        user = session.scalar(select(User).where(User.employee_id == employee_id))
        if not user:
            return None
        if not user.password_salt or not user.password_hash:
            return None
        if not verify_password(password, user.password_hash, user.password_salt):
            return None
        return _serialize_user(user)


def change_password(user_id: int, new_password: str) -> None:
    ok, message = validate_password_strength(new_password)
    if not ok:
        raise ValueError(message)
    with session_scope() as session:
        user = session.get(User, user_id)
        if not user:
            raise ValueError("Usuario no encontrado")
        pwd_hash, salt = hash_password(new_password)
        user.password_hash = pwd_hash
        user.password_salt = salt
        user.must_change_password = False


def create_user(name: str, password: str, role_id: int, *, employee_id: str | None = None, must_change: bool = True) -> Dict[str, Any]:
    ok, message = validate_password_strength(password)
    if not ok:
        raise ValueError(message)
    employee_id = (employee_id or secrets.token_hex(4).upper())
    with session_scope() as session:
        if session.scalar(select(User).where(User.employee_id == employee_id)):
            raise ValueError("El ID de empleado ya existe")
        role = session.get(Role, role_id)
        if not role:
            raise ValueError("Rol no encontrado")
        pwd_hash, salt = hash_password(password)
        user = User(
            employee_id=employee_id,
            name=name,
            password_hash=pwd_hash,
            password_salt=salt,
            must_change_password=must_change,
            role=role,
        )
        session.add(user)
        session.flush()
        return _serialize_user(user)


def list_users() -> List[Dict[str, Any]]:
    with session_scope() as session:
        users = session.scalars(select(User)).all()
        return [_serialize_user(u) for u in users]


def assign_role(user_id: int, role_id: int) -> None:
    with session_scope() as session:
        user = session.get(User, user_id)
        if not user:
            raise ValueError("Usuario no encontrado")
        role = session.get(Role, role_id)
        if not role:
            raise ValueError("Rol no encontrado")
        user.role = role


def reset_password(user_id: int, new_password: str) -> None:
    ok, message = validate_password_strength(new_password)
    if not ok:
        raise ValueError(message)
    with session_scope() as session:
        user = session.get(User, user_id)
        if not user:
            raise ValueError("Usuario no encontrado")
        pwd_hash, salt = hash_password(new_password)
        user.password_hash = pwd_hash
        user.password_salt = salt
        user.must_change_password = True
