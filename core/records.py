from __future__ import annotations

import json
import os
import tempfile
from typing import Dict, Any, List, Optional

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")
HISTORY_PATH = os.path.join(CONFIG_DIR, "history.json")

DEFAULT_HISTORY: Dict[str, Any] = {
    "quotes": [],
    "sales": [],
    "clients": [],
}

_cache: Dict[str, Any] | None = None


def _ensure_dir() -> None:
    os.makedirs(CONFIG_DIR, exist_ok=True)


def _validate(history: Dict[str, Any]) -> Dict[str, Any]:
    data = dict(DEFAULT_HISTORY)
    if not isinstance(history, dict):
        return data
    quotes = history.get("quotes", [])
    if isinstance(quotes, list):
        data["quotes"] = [q for q in quotes if isinstance(q, dict)]
    sales = history.get("sales", [])
    if isinstance(sales, list):
        data["sales"] = [s for s in sales if isinstance(s, dict)]
    clients = history.get("clients", [])
    if isinstance(clients, list):
        data["clients"] = [c for c in clients if isinstance(c, dict)]
    return data


def load_history() -> Dict[str, Any]:
    global _cache
    if _cache is not None:
        return json.loads(json.dumps(_cache))
    _ensure_dir()
    if not os.path.exists(HISTORY_PATH):
        save_history(DEFAULT_HISTORY)
        _cache = dict(DEFAULT_HISTORY)
        return json.loads(json.dumps(_cache))
    try:
        with open(HISTORY_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        _cache = _validate(data)
    except Exception:
        _cache = dict(DEFAULT_HISTORY)
    return json.loads(json.dumps(_cache))


def save_history(history: Dict[str, Any]) -> None:
    global _cache
    _ensure_dir()
    valid = _validate(history)
    fd, tmp_path = tempfile.mkstemp(prefix="history_", suffix=".json", dir=CONFIG_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(valid, fh, indent=2, ensure_ascii=False)
        os.replace(tmp_path, HISTORY_PATH)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    _cache = dict(valid)


def _upsert(collection: List[Dict[str, Any]], record: Dict[str, Any], key: str) -> None:
    record_id = record.get(key)
    if not record_id:
        collection.append(record)
        return
    for idx, existing in enumerate(collection):
        if existing.get(key) == record_id:
            collection[idx] = record
            return
    collection.append(record)


def add_quote(record: Dict[str, Any]) -> None:
    history = load_history()
    quotes: List[Dict[str, Any]] = history.get("quotes", [])
    record.setdefault("sales", [])
    _upsert(quotes, record, "id")
    history["quotes"] = quotes
    save_history(history)


def add_sale(record: Dict[str, Any]) -> None:
    history = load_history()
    sales: List[Dict[str, Any]] = history.get("sales", [])
    _upsert(sales, record, "id")
    history["sales"] = sales
    quote_id = record.get("quote_id")
    if quote_id:
        quotes: List[Dict[str, Any]] = history.get("quotes", [])
        for quote in quotes:
            if quote.get("id") == quote_id:
                sales_list = quote.setdefault("sales", [])
                if record.get("id") not in sales_list:
                    sales_list.append(record.get("id"))
                break
    save_history(history)


def get_quotes() -> List[Dict[str, Any]]:
    history = load_history()
    quotes = history.get("quotes", [])
    def sort_key(q: Dict[str, Any]) -> str:
        return q.get("created_at") or ""
    return sorted(quotes, key=sort_key, reverse=True)


def get_sales() -> List[Dict[str, Any]]:
    history = load_history()
    sales = history.get("sales", [])
    def sort_key(s: Dict[str, Any]) -> str:
        return s.get("created_at") or ""
    return sorted(sales, key=sort_key, reverse=True)


def add_client(record: Dict[str, Any]) -> None:
    history = load_history()
    clients: List[Dict[str, Any]] = history.get("clients", [])
    _upsert(clients, record, "id")
    history["clients"] = clients
    save_history(history)


def get_clients() -> List[Dict[str, Any]]:
    history = load_history()
    clients = history.get("clients", [])
    def sort_key(client: Dict[str, Any]) -> str:
        return (client.get("nombre") or client.get("razon_social") or "").lower()
    return sorted(clients, key=sort_key)


def delete_quote(quote_id: str) -> None:
    if not quote_id:
        return
    history = load_history()
    quotes = history.get("quotes", [])
    history["quotes"] = [q for q in quotes if q.get("id") != quote_id]
    save_history(history)


def delete_quote(quote_id: str) -> None:
    if not quote_id:
        return
    history = load_history()
    quotes = history.get("quotes", [])
    history["quotes"] = [q for q in quotes if q.get("id") != quote_id]
    save_history(history)
