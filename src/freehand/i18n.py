"""Interface language for Freehand's own words.

English is the source language: every message is written in English in the code and, when the chosen
language is Simplified Chinese (``"zh"``), looked up in a translation table.  Model output, code, paths,
terminal output and model/provider diagnostics are never translated.

The choice lives in ``config.json`` under ``"language"`` (written by ``/language`` in the terminal, by the
Appearance settings of the web interface, or by :func:`set_language`); ``FREEHAND_LANGUAGE`` overrides it
for one process.  Unknown values fall back to English.
"""
from __future__ import annotations

import os
import re
from typing import Any

LANGUAGES = {"en": "English", "zh": "简体中文"}
DEFAULT = "en"
ENV = "FREEHAND_LANGUAGE"

_ALIASES = {
    "en": "en", "english": "en", "en-us": "en", "en-gb": "en",
    "zh": "zh", "zh-cn": "zh", "zh_cn": "zh", "zh-hans": "zh", "zh-hans-cn": "zh", "cn": "zh",
    "chinese": "zh", "简体中文": "zh", "中文": "zh",
}


def normalize(value: object) -> str:
    """The code for *value* ("en"/"zh"), or "" when it names no language Freehand has."""
    if not isinstance(value, str):
        return ""
    return _ALIASES.get(value.strip().lower(), "")


def _stored() -> str:
    try:
        from freehand import session
        return normalize(session.load_settings().get("language"))
    except Exception:                      # noqa: BLE001 - a broken config must not break printing
        return ""


def _resolve() -> str:
    forced = normalize(os.environ.get(ENV, ""))
    return forced or _stored() or DEFAULT


_cache: str | None = None


def current() -> str:
    """The active interface language: FREEHAND_LANGUAGE, else the saved setting, else English."""
    global _cache
    if _cache is None:
        _cache = _resolve()
    return _cache


def clear_cache() -> None:
    """Forget the resolved language: the next :func:`current` reads the setting and the environment again."""
    global _cache
    _cache = None


def set_language(value: str) -> str:
    """Save the interface language to config.json and make it current. Returns the stored code."""
    code = normalize(value)
    if not code:
        raise ValueError(f"language must be one of: {', '.join(LANGUAGES)}")
    from freehand import session
    session.save_setting("language", code)
    global _cache
    _cache = code
    return code


# --- translation tables ------------------------------------------------------------------------------------ #
#  The tables live next to this module, one per area (tui.py / cli.py), so that each can be read on its own:
#  ``ZH`` maps an exact English string to Chinese; ``PATTERNS`` maps a regular expression (with groups) to a
#  replacement that may use \1 … for the groups.  Strings without an entry are shown in English.
try:
    from freehand import i18n_zh_tui, i18n_zh_cli
    _TABLES = (i18n_zh_tui, i18n_zh_cli)
except ImportError:                        # bare runtime copy without the package around it
    _TABLES = ()

ZH: dict[str, str] = {}
_PATTERNS: list[tuple[re.Pattern[str], str]] = []
for _table in _TABLES:
    ZH.update(getattr(_table, "ZH", {}))
    for _pattern, _replacement in getattr(_table, "PATTERNS", ()):
        _PATTERNS.append((re.compile(_pattern), _replacement))


def t(text: str) -> str:
    """Translate one of Freehand's own strings into the active language; English comes back as it is."""
    if not isinstance(text, str) or not text or current() == DEFAULT:
        return text
    translated = ZH.get(text)
    if translated is not None:
        return translated
    for pattern, replacement in _PATTERNS:
        if pattern.search(text):
            return pattern.sub(replacement, text)
    return text


def table_size() -> dict[str, Any]:
    """How many translations are loaded (for `freehand doctor` and tests)."""
    return {"languages": dict(LANGUAGES), "current": current(), "entries": len(ZH), "patterns": len(_PATTERNS)}
