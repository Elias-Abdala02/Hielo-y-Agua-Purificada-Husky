from __future__ import annotations

import secrets
from typing import Any, Dict, List, Optional

from sqlalchemy import select, func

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
        "can_roles": role.can_roles,
        "can_accounts": role.can_accounts,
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
        "can_roles",
        "can_accounts",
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


def _generate_employee_id(session) -> str:
    while True:
        candidate = secrets.token_hex(4).upper()
        exists = session.scalar(select(User.id).where(User.employee_id == candidate))
        if not exists:
            return candidate


def list_roles() -> List[Dict[str, Any]]:
    with session_scope() as session:
        roles = session.scalars(select(Role)).all()
        return [_serialize_role(r) for r in roles]


def get_role(role_id: int) -> Optional[Dict[str, Any]]:
    with session_scope() as session:
        role = session.get(Role, role_id)
        return _serialize_role(role) if role else None


def create_role(name: str, permissions: Dict[str, bool], *, read_only: bool = False) -> Dict[str, Any]:
    name = (name or "").strip()
    if not name:
        raise ValueError("El nombre del rol es obligatorio")
    with session_scope() as session:
        if session.scalar(select(Role).where(Role.name == name)):
            raise ValueError("Ya existe un rol con ese nombre")
        role = Role(
            name=name,
            read_only=read_only,
            **{key: bool(permissions.get(key, False)) for key in permissions},
        )
        session.add(role)
        session.flush()
        return _serialize_role(role)


def update_role(role_id: int, name: str, permissions: Dict[str, bool], *, read_only: bool | None = None) -> Dict[str, Any]:
    name = (name or "").strip()
    if not name:
        raise ValueError("El nombre del rol es obligatorio")
    with session_scope() as session:
        role = session.get(Role, role_id)
        if not role:
            raise ValueError("Rol no encontrado")
        if role.name == "Admin" and name != "Admin":
            raise ValueError("No puedes cambiar el nombre del rol Admin")
        role.name = name
        if read_only is not None:
            role.read_only = read_only
        for key in permissions:
            setattr(role, key, bool(permissions.get(key, False)))
        session.flush()
        return _serialize_role(role)


def delete_role(role_id: int) -> None:
    with session_scope() as session:
        role = session.get(Role, role_id)
        if not role:
            return
        if role.name == "Admin":
            raise ValueError("El rol Admin no puede eliminarse")
        users_count = session.scalar(select(User).where(User.role_id == role_id).count())
        if users_count:
            raise ValueError("Hay cuentas asociadas a este rol")
        session.delete(role)


def get_user(user_id: int) -> Optional[Dict[str, Any]]:
    with session_scope() as session:
        user = session.get(User, user_id)
        return _serialize_user(user) if user else None


def get_user_by_employee(employee_id: str) -> Optional[Dict[str, Any]]:
    employee_id = (employee_id or "").strip().upper()
    if not employee_id:
        return None
    with session_scope() as session:
        user = session.scalar(select(User).where(User.employee_id == employee_id))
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
    with session_scope() as session:
        if employee_id:
            employee_id = employee_id.strip().upper()
            if not employee_id:
                employee_id = _generate_employee_id(session)
            elif session.scalar(select(User.id).where(User.employee_id == employee_id)):
                raise ValueError("El ID de empleado ya existe")
        else:
            employee_id = _generate_employee_id(session)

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
        users_list = session.scalars(select(User)).all()
        return [_serialize_user(u) for u in users_list]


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
