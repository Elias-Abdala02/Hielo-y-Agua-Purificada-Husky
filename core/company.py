from __future__ import annotations

import json
from typing import Any, Dict

from sqlalchemy import select

from .db import session_scope
from .models import CompanyInfo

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


def _normalize(data: Dict[str, Any]) -> Dict[str, Any]:
    payload = dict(DEFAULTS)
    if not isinstance(data, dict):
        return payload

    payload["name"] = str(data.get("name") or payload["name"]).strip()
    payload["address"] = str(data.get("address") or "").strip()
    payload["notes"] = str(data.get("notes") or "").strip()

    phones = []
    for entry in data.get("phones", []):
        if not isinstance(entry, dict):
            continue
        number = str(entry.get("number") or "").strip()
        label = str(entry.get("label") or "").strip()
        include = bool(entry.get("include", False)) and bool(number)
        if not number:
            continue
        phones.append({"label": label, "number": number, "include": include})
    payload["phones"] = phones or list(DEFAULTS["phones"])

    emails = []
    for entry in data.get("emails", []):
        if not isinstance(entry, dict):
            continue
        email_addr = str(entry.get("email") or "").strip()
        label = str(entry.get("label") or "").strip()
        include = bool(entry.get("include", False)) and bool(email_addr)
        if not email_addr:
            continue
        emails.append({"label": label, "email": email_addr, "include": include})
    payload["emails"] = emails or list(DEFAULTS["emails"])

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
    payload["custom_fields"] = custom_fields

    return payload


def load_company() -> Dict[str, Any]:
    global _cache
    if _cache is not None:
        return dict(_cache)

    with session_scope() as session:
        company = session.scalar(select(CompanyInfo))
        if company is None:
            _cache = dict(DEFAULTS)
        else:
            _cache = {
                "name": company.name,
                "address": company.address or "",
                "phones": json.loads(company.phones or "[]"),
                "emails": json.loads(company.emails or "[]"),
                "notes": company.notes or "",
                "custom_fields": json.loads(company.custom_fields or "[]"),
            }
    return dict(_cache)


def save_company(data: Dict[str, Any]) -> None:
    global _cache
    payload = _normalize(data)

    with session_scope() as session:
        company = session.scalar(select(CompanyInfo))
        if company is None:
            company = CompanyInfo(name=payload["name"])
            session.add(company)
        company.name = payload["name"]
        company.address = payload["address"]
        company.phones = json.dumps(payload["phones"], ensure_ascii=False)
        company.emails = json.dumps(payload["emails"], ensure_ascii=False)
        company.notes = payload["notes"]
        company.custom_fields = json.dumps(payload["custom_fields"], ensure_ascii=False)

    _cache = dict(payload)


def refresh_company(new_data: Dict[str, Any] | None = None) -> Dict[str, Any]:
    global _cache
    if new_data is not None:
        save_company(new_data)
        return dict(_cache)
    return load_company()
