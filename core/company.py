from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .db import session_scope
from .models import CompanyCustomField, CompanyEmail, CompanyInfo, CompanyPhone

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

    phones: List[Dict[str, Any]] = []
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

    emails: List[Dict[str, Any]] = []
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

    custom_fields: List[Dict[str, Any]] = []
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
        company = session.scalar(
            select(CompanyInfo).options(
                selectinload(CompanyInfo.phones),
                selectinload(CompanyInfo.emails),
                selectinload(CompanyInfo.custom_fields),
            )
        )
        if company is None:
            _cache = dict(DEFAULTS)
        else:
            phones = sorted(company.phones, key=lambda item: item.sort_order if item.sort_order is not None else 0)
            emails = sorted(company.emails, key=lambda item: item.sort_order if item.sort_order is not None else 0)
            custom_fields = sorted(
                company.custom_fields,
                key=lambda item: item.sort_order if item.sort_order is not None else 0,
            )
            _cache = {
                "name": company.name,
                "address": company.address or "",
                "phones": [
                    {
                        "label": phone.label or "",
                        "number": phone.number,
                        "include": bool(phone.include),
                    }
                    for phone in phones
                ] or list(DEFAULTS["phones"]),
                "emails": [
                    {
                        "label": email.label or "",
                        "email": email.email,
                        "include": bool(email.include),
                    }
                    for email in emails
                ] or list(DEFAULTS["emails"]),
                "notes": company.notes or "",
                "custom_fields": [
                    {
                        "label": field.label or "",
                        "value": field.value or "",
                        "include": bool(field.include),
                    }
                    for field in custom_fields
                ],
            }
    return dict(_cache)


def save_company(data: Dict[str, Any]) -> None:
    global _cache
    payload = _normalize(data)

    with session_scope() as session:
        company = session.scalar(
            select(CompanyInfo).options(
                selectinload(CompanyInfo.phones),
                selectinload(CompanyInfo.emails),
                selectinload(CompanyInfo.custom_fields),
            )
        )
        if company is None:
            company = CompanyInfo(name=payload["name"])
            session.add(company)
        company.name = payload["name"]
        company.address = payload["address"]
        company.notes = payload["notes"]
        company.phones.clear()
        company.emails.clear()
        company.custom_fields.clear()

        for idx, phone in enumerate(payload["phones"]):
            company.phones.append(
                CompanyPhone(
                    label=phone.get("label") or None,
                    number=phone.get("number") or "",
                    include=bool(phone.get("include", False)),
                    sort_order=idx,
                )
            )

        for idx, email in enumerate(payload["emails"]):
            company.emails.append(
                CompanyEmail(
                    label=email.get("label") or None,
                    email=email.get("email") or "",
                    include=bool(email.get("include", False)),
                    sort_order=idx,
                )
            )

        for idx, field in enumerate(payload["custom_fields"]):
            company.custom_fields.append(
                CompanyCustomField(
                    label=field.get("label") or None,
                    value=field.get("value") or None,
                    include=bool(field.get("include", False)),
                    sort_order=idx,
                )
            )

    _cache = dict(payload)


def refresh_company(new_data: Dict[str, Any] | None = None) -> Dict[str, Any]:
    global _cache
    if new_data is not None:
        save_company(new_data)
        return dict(_cache)
    return load_company()
