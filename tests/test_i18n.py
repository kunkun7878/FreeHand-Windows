"""The interface language: setting resolution, translation lookup and the saved choice."""
from __future__ import annotations

import pytest

from freehand import i18n, session


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    # a clean slate for every test: no environment override, a remembered stored setting
    monkeypatch.delenv(i18n.ENV, raising=False)
    monkeypatch.delenv("FREEHAND_LANGUAGE", raising=False)
    i18n.clear_cache()
    yield
    i18n.clear_cache()


def test_normalize_accepts_the_names_a_person_writes():
    assert i18n.normalize("en") == "en" and i18n.normalize("EN") == "en"
    assert i18n.normalize("zh") == "zh" and i18n.normalize("zh-CN") == "zh" and i18n.normalize("中文") == "zh"
    assert i18n.normalize("fr") == "" and i18n.normalize(None) == "" and i18n.normalize(3) == ""


def test_english_is_the_default_and_changes_nothing(monkeypatch):
    monkeypatch.setattr(session, "load_settings", lambda: {})
    i18n.clear_cache()
    assert i18n.current() == "en"
    assert i18n.t("Settings") == "Settings"
    assert i18n.t("") == ""


def test_the_saved_setting_selects_chinese(monkeypatch, tmp_path):
    monkeypatch.setenv("FREEHAND_HOME", str(tmp_path))
    session.save_setting("language", "zh")
    i18n.clear_cache()
    assert i18n.current() == "zh"
    assert session.load_settings()["language"] == "zh"


def test_the_environment_overrides_the_setting(monkeypatch, tmp_path):
    monkeypatch.setenv("FREEHAND_HOME", str(tmp_path))
    session.save_setting("language", "zh")
    i18n.clear_cache()
    monkeypatch.setenv(i18n.ENV, "en")
    i18n.clear_cache()
    assert i18n.current() == "en"


def test_set_language_validates_and_saves(monkeypatch, tmp_path):
    monkeypatch.setenv("FREEHAND_HOME", str(tmp_path))
    i18n.clear_cache()
    assert i18n.set_language("zh-CN") == "zh"
    assert session.load_settings()["language"] == "zh"
    assert i18n.current() == "zh"
    with pytest.raises(ValueError):
        i18n.set_language("klingon")


def test_an_unknown_saved_value_falls_back_to_english(monkeypatch):
    monkeypatch.setattr(session, "load_settings", lambda: {"language": "xx"})
    i18n.clear_cache()
    assert i18n.current() == "en"


def test_every_table_entry_is_a_non_empty_translation():
    from freehand import i18n_zh_cli, i18n_zh_tui
    for table in (i18n_zh_tui, i18n_zh_cli):
        for source, translated in table.ZH.items():
            assert isinstance(source, str) and source and isinstance(translated, str) and translated
            assert translated != source, f"{source!r} is not translated"


def test_translations_apply_only_in_chinese(monkeypatch):
    monkeypatch.setattr(session, "load_settings", lambda: {"language": "zh"})
    i18n.clear_cache()
    translated = [(key, value) for key, value in i18n.ZH.items() if key != value]
    if not translated:                       # nothing translated yet in a bare runtime copy
        pytest.skip("no translation table in this checkout")
    key, value = translated[0]
    assert i18n.t(key) == value
    monkeypatch.setenv(i18n.ENV, "en")
    i18n.clear_cache()
    assert i18n.t(key) == key
