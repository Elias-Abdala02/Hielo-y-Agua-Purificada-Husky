from __future__ import annotations

import os

from sqlalchemy.exc import OperationalError

from .db import Base, engine, session_scope
from .models import AppSetting


class DatabaseInitializationError(RuntimeError):
    """Raised when the application cannot initialise or validate the database."""


APP_TOKEN_KEY = "app_token"


def ensure_schema() -> None:
    """Create database schema (if needed) and verify the application token."""
    try:
        Base.metadata.create_all(bind=engine)
    except OperationalError as exc:
        raise DatabaseInitializationError(
            "Base de datos no alcanzable o credenciales inválidas."
        ) from exc

    _verify_app_token()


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
