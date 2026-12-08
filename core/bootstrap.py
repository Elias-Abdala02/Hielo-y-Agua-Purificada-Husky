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
    CompanyCustomField,
    CompanyEmail,
    CompanyInfo,
    CompanyPhone,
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

    def _columns(table: str) -> set[str]:
        try:
            return {col["name"] for col in inspector.get_columns(table)}
        except Exception:
            return set()

    def _has_fk(table: str, name: str) -> bool:
        try:
            return any(fk["name"] == name for fk in inspector.get_foreign_keys(table))
        except Exception:
            return False

    with engine.begin() as conn:
        # Drop legacy JSON columns and migrate company info data
        company_cols = _columns("company_info")
        if {"phones", "emails", "custom_fields"} & company_cols:
            _migrate_company_info(conn)
            drop_cols = [col for col in ("phones", "emails", "custom_fields") if col in company_cols]
            for col in drop_cols:
                conn.exec_driver_sql(f"ALTER TABLE company_info DROP COLUMN IF EXISTS {col}")

        # Quotes table cleanup
        quote_cols = _columns("quotes")
        for col in ("client_name", "client_phone", "address"):
            if col in quote_cols:
                conn.exec_driver_sql(f"ALTER TABLE quotes DROP COLUMN IF EXISTS {col}")

        # Sales table cleanup
        sale_cols = _columns("sales")
        for col in ("client_name", "client_phone", "address"):
            if col in sale_cols:
                conn.exec_driver_sql(f"ALTER TABLE sales DROP COLUMN IF EXISTS {col}")

        # Inventory entries: drop redundant product_name, enforce FK
        inv_cols = _columns("inventory_entries")
        if "product_name" in inv_cols:
            conn.exec_driver_sql("ALTER TABLE inventory_entries DROP COLUMN IF EXISTS product_name")
        if "inventory_entries" in inspector.get_table_names():
            conn.exec_driver_sql("DELETE FROM inventory_entries WHERE product_id IS NULL OR product_id = ''")
            conn.exec_driver_sql(
                "DELETE FROM inventory_entries "
                "WHERE product_id IS NOT NULL AND product_id NOT IN (SELECT id FROM products)"
            )
            conn.exec_driver_sql("ALTER TABLE inventory_entries ALTER COLUMN product_id SET NOT NULL")
            if not _has_fk("inventory_entries", "inventory_entries_product_id_fkey"):
                conn.exec_driver_sql(
                    "ALTER TABLE inventory_entries "
                    "ADD CONSTRAINT inventory_entries_product_id_fkey "
                    "FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT"
                )

        # Favor balances: drop redundant label, enforce FK
        favor_cols = _columns("favor_balances")
        if "product_label" in favor_cols:
            conn.exec_driver_sql("ALTER TABLE favor_balances DROP COLUMN IF EXISTS product_label")
        if "favor_balances" in inspector.get_table_names():
            conn.exec_driver_sql("DELETE FROM favor_balances WHERE product_id IS NULL OR product_id = ''")
            conn.exec_driver_sql(
                "DELETE FROM favor_balances "
                "WHERE product_id IS NOT NULL AND product_id NOT IN (SELECT id FROM products)"
            )
            conn.exec_driver_sql("ALTER TABLE favor_balances ALTER COLUMN product_id SET NOT NULL")
            if not _has_fk("favor_balances", "favor_balances_product_id_fkey"):
                conn.exec_driver_sql(
                    "ALTER TABLE favor_balances "
                    "ADD CONSTRAINT favor_balances_product_id_fkey "
                    "FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT"
                )

        # Ensure password_salt exists for legacy databases
        user_cols = _columns("users")
        if "password_salt" not in user_cols:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN password_salt VARCHAR(64)")

        # Ensure new role permission columns exist
        role_cols = _columns("roles")
        if "can_roles" not in role_cols:
            conn.exec_driver_sql("ALTER TABLE roles ADD COLUMN can_roles BOOLEAN NOT NULL DEFAULT FALSE")
        if "can_accounts" not in role_cols:
            conn.exec_driver_sql("ALTER TABLE roles ADD COLUMN can_accounts BOOLEAN NOT NULL DEFAULT FALSE")

    # Refresh inspector after DDL
    inspector = inspect(engine)


def _migrate_company_info(conn) -> None:
    """Move legacy JSON contact data into normalized tables."""
    # Avoid re-seeding if data already migrated
    phones_exists = conn.exec_driver_sql("SELECT 1 FROM company_phones LIMIT 1").first() is not None
    emails_exists = conn.exec_driver_sql("SELECT 1 FROM company_emails LIMIT 1").first() is not None
    fields_exists = conn.exec_driver_sql("SELECT 1 FROM company_custom_fields LIMIT 1").first() is not None
    if phones_exists or emails_exists or fields_exists:
        return

    result = conn.exec_driver_sql(
        "SELECT id, COALESCE(phones, '[]') AS phones, "
        "COALESCE(emails, '[]') AS emails, COALESCE(custom_fields, '[]') AS custom_fields "
        "FROM company_info"
    )
    rows = result.fetchall()
    for row in rows:
        company_id = row[0]
        phones = json.loads(row[1])
        emails = json.loads(row[2])
        custom_fields = json.loads(row[3])

        for idx, phone in enumerate(phones):
            number = (phone.get("number") or "").strip()
            if not number:
                continue
            label = (phone.get("label") or "").strip() or None
            include = bool(phone.get("include", False))
            conn.exec_driver_sql(
                "INSERT INTO company_phones (company_id, label, number, include, sort_order) "
                "VALUES (%s, %s, %s, %s, %s)",
                (company_id, label, number, include, idx),
            )

        for idx, email in enumerate(emails):
            address = (email.get("email") or "").strip()
            if not address:
                continue
            label = (email.get("label") or "").strip() or None
            include = bool(email.get("include", False))
            conn.exec_driver_sql(
                "INSERT INTO company_emails (company_id, label, email, include, sort_order) "
                "VALUES (%s, %s, %s, %s, %s)",
                (company_id, label, address, include, idx),
            )

        for idx, field in enumerate(custom_fields):
            label = (field.get("label") or "").strip()
            value = (field.get("value") or "").strip()
            include = bool(field.get("include", False))
            if not label and not value:
                continue
            conn.exec_driver_sql(
                "INSERT INTO company_custom_fields (company_id, label, value, include, sort_order) "
                "VALUES (%s, %s, %s, %s, %s)",
                (company_id, label or None, value or None, include, idx),
            )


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
            company = CompanyInfo(
                name=DEFAULT_COMPANY["name"],
                address=DEFAULT_COMPANY.get("address"),
                notes=DEFAULT_COMPANY.get("notes"),
            )
            session.add(company)
            session.flush()

            for idx, phone in enumerate(DEFAULT_COMPANY.get("phones", [])):
                number = (phone.get("number") or "").strip()
                if not number:
                    continue
                session.add(
                    CompanyPhone(
                        company_id=company.id,
                        label=(phone.get("label") or "").strip() or None,
                        number=number,
                        include=bool(phone.get("include", False)),
                        sort_order=idx,
                    )
                )

            for idx, email in enumerate(DEFAULT_COMPANY.get("emails", [])):
                address = (email.get("email") or "").strip()
                if not address:
                    continue
                session.add(
                    CompanyEmail(
                        company_id=company.id,
                        label=(email.get("label") or "").strip() or None,
                        email=address,
                        include=bool(email.get("include", False)),
                        sort_order=idx,
                    )
                )

            for idx, field in enumerate(DEFAULT_COMPANY.get("custom_fields", [])):
                label = (field.get("label") or "").strip()
                value = (field.get("value") or "").strip()
                include = bool(field.get("include", False))
                if not label and not value:
                    continue
                session.add(
                    CompanyCustomField(
                        company_id=company.id,
                        label=label or None,
                        value=value or None,
                        include=include,
                        sort_order=idx,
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
            can_roles=True,
            can_accounts=True,
            read_only=False,
        )
        session.add(admin_role)
        session.flush()
    else:
        # Ensure admin role has full permissions if columns were added después
        admin_role.can_dashboard = True
        admin_role.can_cotizador = True
        admin_role.can_sales = True
        admin_role.can_calendar = True
        admin_role.can_clients = True
        admin_role.can_haf = True
        admin_role.can_inventory = True
        admin_role.can_prices = True
        admin_role.can_company = True
        admin_role.can_roles = True
        admin_role.can_accounts = True

    default_employee = (os.getenv("HUSKY_ADMIN_EMPLOYEE_ID") or "0000ABCD").upper()
    admin_password = os.getenv("HUSKY_ADMIN_PASSWORD")
    admin_name = os.getenv("HUSKY_ADMIN_NAME") or "Administrador"

    admin_user = session.scalar(select(User).where(User.employee_id == default_employee))
    if admin_user is None or not admin_user.password_salt:
        if not admin_password:
            raise DatabaseInitializationError(
                "Configura HUSKY_ADMIN_PASSWORD antes de crear el administrador inicial."
            )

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
