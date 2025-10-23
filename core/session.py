from __future__ import annotations

from typing import Dict, Optional

_current_user: Optional[Dict] = None


def set_current_user(user: Dict | None) -> None:
    global _current_user
    _current_user = user


def get_current_user() -> Optional[Dict]:
    return _current_user


def clear_current_user() -> None:
    set_current_user(None)
