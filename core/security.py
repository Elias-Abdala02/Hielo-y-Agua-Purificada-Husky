from __future__ import annotations

import hashlib
import secrets
import string


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    if salt is None:
        salt = secrets.token_hex(16)
    hashed = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return hashed, salt


def verify_password(password: str, password_hash: str, salt: str) -> bool:
    expected, _ = hash_password(password, salt)
    return expected == password_hash


def validate_password_strength(password: str) -> tuple[bool, str]:
    if len(password) < 8:
        return False, "La contraseña debe tener al menos 8 caracteres."
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_symbol = any(c in string.punctuation for c in password)
    if not (has_upper and has_lower and has_digit and has_symbol):
        return False, "Debe incluir mayúsculas, minúsculas, dígitos y caracteres especiales."
    return True, ""
