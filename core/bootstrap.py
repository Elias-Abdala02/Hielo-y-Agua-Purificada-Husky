from __future__ import annotations

import json
import os
from decimal import Decimal
from sqlalchemy import select, inspect

from .security import hash_password

from sqlalchemy.exc import OperationalError

from .db import Base, engine, session_scope
from .models import (
    AppSetting,
    CompanyInfo,
    FavorBalance,
    InventoryEntry,
    PriceTier,
    Product,
    Role,
    ShippingConfig,
    ShippingMinimum,
    User,
)


class DatabaseInitializationError(RuntimeError):
    """Raised when the application cannot initialise or validate the database."""


APP_TOKEN_KEY = "app_token"
TIME_STEP_KEY = "time_step_min"
DEFAULT_TIME_STEP = 15

DEFAULT_PRODUCTS = [
    {
        "id": "bolsas_5kg",
        "name": "Bolsas 5 kg",
        "enabled": True,
        "tiers": [
            (1, 5, Decimal("25.00")),
            (6, 24, Decimal("22.00")),
            (25, 49, Decimal("20.00")),
            (50, 99, Decimal("18.00")),
            (100, 200, Decimal("16.00")),
        ],
        "min_for_delivery": 10,
    },
    {
        "id": "bolsones",
        "name": "Bolsones",
        "enabled": True,
        "tiers": [
            (1, 5, Decimal("70.00")),
            (6, 10, Decimal("63.00")),
            (11, 19, Decimal("57.00")),
            (20, 100, Decimal("52.00")),
        ],
        "min_for_delivery": 3,
    },
]

DEFAULT_SHIPPING = {
    "flat_rate": Decimal("20.00"),
    "flat_until_km": Decimal("3.00"),
    "extra_per_km": Decimal("10.00"),
}

DEFAULT_COMPANY = {
    "name": "Hielo Husky",
    "address": "",
    "phones": [{"label": "Principal", "number": "", "include": True}],
    "emails": [{"label": "Contacto", "email": "", "include": True}],
    "notes": "",
    "custom_fields": [],
}


def ensure_schema() -> None:
    """Create database schema (if needed) and verify the application token."""
    try:
        Base.metadata.create_all(bind=engine)
    except OperationalError as exc:
        raise DatabaseInitializationError(
            "Base de datos no alcanzable o credenciales inválidas."
        ) from exc

    _ensure_columns()

    _verify_app_token()
    _seed_defaults()


def _ensure_columns() -> None:
    inspector = inspect(engine)
    with engine.connect() as conn:
        columns = {col['name'] for col in inspector.get_columns('favor_balances')}
        if 'product_label' not in columns:
            conn.exec_driver_sql("ALTER TABLE favor_balances ADD COLUMN product_label VARCHAR(255)")

        columns = {col['name'] for col in inspector.get_columns('users')}
        if 'password_salt' not in columns:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN password_salt VARCHAR(64)")


def _verify_app_token() -> None:
    token = os.getenv("HUSKY_APP_TOKEN")
    if not token:
        raise DatabaseInitializationError(
            "Falta la variable de entorno HUSKY_APP_TOKEN para validar la conexión."
        )

    with session_scope() as session:
        setting = session.get(AppSetting, APP_TOKEN_KEY)
        if setting is None:
            session.add(AppSetting(key=APP_TOKEN_KEY, value=token))
            return

        if setting.value != token:
            raise DatabaseInitializationError(
                "La base de datos no pertenece a esta instalación (token inválido)."
            )


def _seed_defaults() -> None:
    with session_scope() as session:
        # Tiempo mínimo (app setting)
        time_setting = session.get(AppSetting, TIME_STEP_KEY)
        if time_setting is None:
            session.add(AppSetting(key=TIME_STEP_KEY, value=str(DEFAULT_TIME_STEP)))

        # Shipping config (única fila)
        config_exists = session.query(ShippingConfig.id).first()
        if not config_exists:
            session.add(
                ShippingConfig(
                    flat_rate=DEFAULT_SHIPPING["flat_rate"],
                    flat_until_km=DEFAULT_SHIPPING["flat_until_km"],
                    extra_per_km=DEFAULT_SHIPPING["extra_per_km"],
                )
            )

        # Productos + tiers + mínimos de envío
        for product_def in DEFAULT_PRODUCTS:
            product = session.get(Product, product_def["id"])
            if not product:
                product = Product(
                    id=product_def["id"],
                    name=product_def["name"],
                    enabled=product_def.get("enabled", True),
                )
                session.add(product)
                session.flush()

            if not product.price_tiers:
                for lo, hi, price in product_def["tiers"]:
                    session.add(
                        PriceTier(
                            product_id=product.id,
                            min_qty=lo,
                            max_qty=hi,
                            price=price,
                        )
                    )

            if not product.shipping_minimums:
                min_qty = int(product_def.get("min_for_delivery", 0))
                session.add(
                    ShippingMinimum(
                        product_id=product.id,
                        min_qty=min_qty,
                    )
                )

        # Información de la empresa
        if not session.query(CompanyInfo.id).first():
            session.add(
                CompanyInfo(
                    name=DEFAULT_COMPANY["name"],
                    address=DEFAULT_COMPANY.get("address"),
                    phones=json.dumps(DEFAULT_COMPANY.get("phones", [])),
                    emails=json.dumps(DEFAULT_COMPANY.get("emails", [])),
                    notes=DEFAULT_COMPANY.get("notes"),
                    custom_fields=json.dumps(DEFAULT_COMPANY.get("custom_fields", [])),
                )
            )

        _seed_roles(session)


def _seed_roles(session) -> None:
    admin_role = session.scalar(select(Role).where(Role.name == "Admin"))
    if admin_role is None:
        admin_role = Role(
            name="Admin",
            can_dashboard=True,
            can_cotizador=True,
            can_sales=True,
            can_calendar=True,
            can_clients=True,
            can_haf=True,
            can_inventory=True,
            can_prices=True,
            can_company=True,
            read_only=False,
        )
        session.add(admin_role)
        session.flush()

    default_employee = (os.getenv("HUSKY_ADMIN_EMPLOYEE_ID") or "0000ABCD").upper()
    admin_password = os.getenv("HUSKY_ADMIN_PASSWORD") or "admin"
    admin_name = os.getenv("HUSKY_ADMIN_NAME") or "Administrador"

    admin_user = session.scalar(select(User).where(User.employee_id == default_employee))
    if admin_user is None:
        pwd_hash, salt = hash_password(admin_password)
        session.add(
            User(
                employee_id=default_employee,
                name=admin_name,
                password_hash=pwd_hash,
                password_salt=salt,
                must_change_password=True,
                role=admin_role,
            )
        )
    else:
        if not getattr(admin_user, "password_salt", None):
            pwd_hash, salt = hash_password(admin_password)
            admin_user.password_hash = pwd_hash
            admin_user.password_salt = salt
            admin_user.must_change_password = True
