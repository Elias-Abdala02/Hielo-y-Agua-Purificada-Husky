from __future__ import annotations

import json
import os
import tempfile
from typing import Any, Dict, List

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")
CONFIG_PATH = os.path.join(CONFIG_DIR, "company.json")

DEFAULTS: Dict[str, Any] = {
    "name": "Hielo Husky",
    "address": "",
    "phones": [
        {"label": "Principal", "number": "", "include": True},
    ],
    "emails": [
        {"label": "Contacto", "email": "", "include": True},
    ],
    "notes": "",
    "custom_fields": [],
}

_cache: Dict[str, Any] | None = None


def _ensure_dir() -> None:
    os.makedirs(CONFIG_DIR, exist_ok=True)


def _normalize_entry(entry: Dict[str, Any], keys: List[str]) -> Dict[str, Any]:
    data = {}
    for key in keys:
        value = entry.get(key, "")
        if not isinstance(value, str):
            value = str(value or "")
        data[key] = value.strip()
    include = entry.get("include", False)
    data["include"] = bool(include)
    label = data.get("label", "")
    value_key = next((k for k in keys if k != "label"), None)
    if value_key and not data.get(value_key):
        data["include"] = False
    if not label:
        data.pop("label", None)
    return data


def _validate(data: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce and sanitize data structure for company configuration."""
    result: Dict[str, Any] = dict(DEFAULTS)

    if not isinstance(data, dict):
        return result

    if "name" in data:
        result["name"] = str(data.get("name") or "").strip()
    if "address" in data:
        result["address"] = str(data.get("address") or "").strip()
    if "notes" in data:
        result["notes"] = str(data.get("notes") or "").strip()

    phones = []
    for entry in data.get("phones", []):
        if not isinstance(entry, dict):
            continue
        normalized = _normalize_entry(entry, ["label", "number"])
        if normalized.get("number"):
            phones.append(normalized)
    result["phones"] = phones or list(DEFAULTS["phones"])

    emails = []
    for entry in data.get("emails", []):
        if not isinstance(entry, dict):
            continue
        normalized = _normalize_entry(entry, ["label", "email"])
        if normalized.get("email"):
            emails.append(normalized)
    result["emails"] = emails or list(DEFAULTS["emails"])

    custom_fields = []
    for entry in data.get("custom_fields", []):
        if not isinstance(entry, dict):
            continue
        label = str(entry.get("label") or "").strip()
        value = str(entry.get("value") or "").strip()
        include = bool(entry.get("include", False))
        if not label and not value:
            continue
        custom_fields.append({"label": label, "value": value, "include": include})
    result["custom_fields"] = custom_fields

    return result


def load_company() -> Dict[str, Any]:
    global _cache
    if _cache is not None:
        return dict(_cache)
    _ensure_dir()
    if not os.path.exists(CONFIG_PATH):
        save_company(DEFAULTS)
        _cache = dict(DEFAULTS)
        return dict(_cache)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        _cache = _validate(data)
    except Exception:
        _cache = dict(DEFAULTS)
    return dict(_cache)


def save_company(data: Dict[str, Any]) -> None:
    global _cache
    _ensure_dir()
    valid = _validate(data)
    fd, tmp_path = tempfile.mkstemp(prefix="company_", suffix=".json", dir=CONFIG_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(valid, fh, indent=2, ensure_ascii=False)
        os.replace(tmp_path, CONFIG_PATH)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    _cache = dict(valid)


def refresh_company(new_data: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Recarga los datos desde disco y actualiza caché."""
    global _cache
    if new_data is not None:
        _cache = _validate(new_data)
    else:
        _cache = load_company()
    return dict(_cache)
