"""Lightweight English / Bangla internationalization helper."""

import json
from pathlib import Path
from typing import Any

from flask import current_app, g, session

TRANSLATIONS_DIR = Path(__file__).resolve().parent / "translations"
_cache: dict[str, dict[str, Any]] = {}


def load_translations() -> None:
    """Load JSON translation dictionaries into memory."""
    _cache.clear()
    for path in TRANSLATIONS_DIR.glob("*.json"):
        with path.open("r", encoding="utf-8") as handle:
            _cache[path.stem] = json.load(handle)


def get_locale() -> str:
    """Resolve active UI language from session, user preference, or default."""
    supported = current_app.config.get("SUPPORTED_LANGUAGES", ("en", "bn"))
    default_lang = current_app.config.get("DEFAULT_LANGUAGE", "en")

    lang = session.get("lang")
    if lang in supported:
        return lang

    user = g.get("user")
    if user and user.get("preferred_lang") in supported:
        return user["preferred_lang"]

    return default_lang


def _lookup(data: dict[str, Any], key: str) -> str | None:
    node: Any = data
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node if isinstance(node, str) else None


def t(key: str, **kwargs: Any) -> str:
    """Translate a dotted key in the active locale with English fallback."""
    if not _cache:
        load_translations()

    lang = get_locale()
    text = _lookup(_cache.get(lang, {}), key)
    if text is None:
        text = _lookup(_cache.get("en", {}), key)
    if text is None:
        return key
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, ValueError):
            return text
    return text
