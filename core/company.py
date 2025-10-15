# core/company.py
from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy import select

from .db import session_scope
from . import models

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


def _normalize_entry(entry: Dict[str, Any], keys: List[str]) -> Dict[str, Any]:
    data: Dict[str, Any] = {}
    for key in keys:
        value = entry.get(key, "")
        if not isinstance(value, str):
            value = str(value or "")
        data[key] = value.strip()
    include = bool(entry.get("include", False))
    data["include"] = include
    label = data.get("label", "")
    value_key = next((k for k in keys if k != "label"), None)
    if value_key and not data.get(value_key):
        data["include"] = False
    if not label:
        data.pop("label", None)
    return data


def _validate(data: Dict[str, Any]) -> Dict[str, Any]:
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
    with session_scope() as session:
        company = session.scalar(select(models.Company).limit(1))
        if not company:
            company = models.Company(**DEFAULTS)
            session.add(company)
            session.flush()
        return {
            "name": company.name,
            "address": company.address or "",
            "notes": company.notes or "",
            "phones": company.phones or list(DEFAULTS["phones"]),
            "emails": company.emails or list(DEFAULTS["emails"]),
            "custom_fields": company.custom_fields or [],
        }


def save_company(data: Dict[str, Any]) -> None:
    payload = _validate(data)
    with session_scope() as session:
        company = session.scalar(select(models.Company).limit(1))
        if not company:
            company = models.Company()
            session.add(company)
        company.name = payload["name"]
        company.address = payload["address"]
        company.notes = payload["notes"]
        company.phones = payload["phones"]
        company.emails = payload["emails"]
        company.custom_fields = payload["custom_fields"]


def refresh_company(new_data: Dict[str, Any] | None = None) -> Dict[str, Any]:
    if new_data is not None:
        save_company(new_data)
        return load_company()
    return load_company()

