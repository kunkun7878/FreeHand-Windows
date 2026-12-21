"""The interface language in the terminal: the saved setting and FREEHAND_LANGUAGE pick the language, English stays
the source (and the default), and what the terminal says of its own comes back in Simplified Chinese (/language,
the /help list, the hints under the input)."""
from __future__ import annotations

import re

import pytest

from fakes import FakeResponses, say
from freehand import i18n, i18n_zh_tui, session
from repl_driver import Driver, wait_until


@pytest.fixture(autouse=True)
def fresh_language(monkeypatch):
    """Each test resolves the language again, and none inherits one from the environment."""
    monkeypatch.delenv(i18n.ENV, raising=False)
    i18n.clear_cache()
    yield
    i18n.clear_cache()


def plain(frags):
    return "".join(text for _, text in frags)


# ---- the setting, the environment and the table ---------------------------------------------------------------------- #
def test_a_saved_language_makes_the_terminal_words_chinese():
    session.save_setting("language", "zh")
    i18n.clear_cache()
    assert i18n.current() == "zh"
    assert i18n.t("? for shortcuts") == "? 查看快捷键"
    assert i18n.t("Nothing to undo in this session.") == "本次会话没有可撤销的内容。"
    assert i18n.t("Write to the model; it reads this before its next step") == "写给模型，它会在下一步之前读到"
    assert i18n.t("Ask anything · / commands · @ files") == "随便问点什么 · / 命令 · @ 文件"
    assert i18n.t("Theme: dark") == "主题：dark"                     # built by an f-string: a pattern, not an entry
    assert i18n.t("Model: gpt-5") == "模型：gpt-5"
    assert i18n.t("5m ago") == "5 分钟前"
    assert i18n.t("Copied 12 characters") == "已复制 12 个字符"


def test_english_comes_back_as_it_is():
    assert i18n.current() == "en"
    for text in ("? for shortcuts", "Theme: dark", "Model: gpt-5", "5m ago", "Copied 12 characters",
                 "Nothing to undo in this session.", "a sentence nobody wrote a translation for"):
        assert i18n.t(text) == text


def test_the_environment_overrides_the_saved_setting(monkeypatch):
    session.save_setting("language", "zh")
    monkeypatch.setenv(i18n.ENV, "en")
    i18n.clear_cache()
    assert i18n.current() == "en"
    assert i18n.t("? for shortcuts") == "? for shortcuts"
    monkeypatch.setenv(i18n.ENV, "zh-CN")
    i18n.clear_cache()
    assert i18n.current() == "zh"
    assert i18n.t("? for shortcuts") == "? 查看快捷键"


def test_an_unknown_language_falls_back_to_english():
    session.save_setting("language", "klingon")
    i18n.clear_cache()
    assert i18n.current() == "en"
    assert i18n.t("? for shortcuts") == "? for shortcuts"
    assert not i18n.normalize("klingon") and not i18n.normalize(None)
    assert i18n.normalize("zh_CN") == "zh" and i18n.normalize("中文") == "zh" and i18n.normalize("EN") == "en"


def test_the_table_is_filled_in_and_its_patterns_are_anchored_and_compile():
    assert len(i18n_zh_tui.ZH) >= 100 and len(i18n_zh_tui.PATTERNS) >= 40
    for english, chinese in i18n_zh_tui.ZH.items():
        assert isinstance(english, str) and english.strip(), "every key names an English string"
        assert isinstance(chinese, str) and chinese.strip(), "every value is the Chinese the terminal shows"
    for pattern, replacement in i18n_zh_tui.PATTERNS:
        assert re.compile(pattern).groups == re.compile(pattern).groups      # it compiles as written
        assert pattern.startswith("^") and pattern.endswith("$"), pattern
        assert isinstance(replacement, str) and replacement.strip(), pattern


# ---- /language in a running session ----------------------------------------------------------------------------------- #
def test_slash_language_saves_the_choice_and_the_input_area_speaks_it(tmp_path):
    srv = FakeResponses([[say("hi")]])
    try:
        session.save_setting("api_base", srv.url)
        drv = Driver(session.create(tmp_path, interactive=True), tmp_path)
        assert plain(drv.app.prompt._hints()) == "? for shortcuts"          # English, as the session started
        drv.send("/language zh\r")
        wait_until(lambda: session.load_settings().get("language") == "zh", what="the saved setting")
        wait_until(lambda: "界面语言：简体中文 (zh)" in drv.out, what="the answer in Chinese")
        wait_until(lambda: plain(drv.app.prompt._hints()) == "? 查看快捷键", what="the hints in Chinese")
        drv.send("/language zh-CN\r")                                       # an alias of the same language
        wait_until(lambda: session.load_settings().get("language") == "zh")
        drv.send("/language en\r")
        wait_until(lambda: session.load_settings().get("language") == "en", what="back to English")
        wait_until(lambda: "Language: English (en)" in drv.out, what="the answer in English")
        wait_until(lambda: plain(drv.app.prompt._hints()) == "? for shortcuts", what="the hints back in English")
        drv.quit()
    finally:
        srv.close()


def test_slash_language_without_an_argument_shows_the_choice_and_a_bad_one_is_refused(tmp_path):
    srv = FakeResponses([[say("hi")]])
    try:
        session.save_setting("api_base", srv.url)
        drv = Driver(session.create(tmp_path, interactive=True), tmp_path)
        drv.send("/language\r")
        wait_until(lambda: drv.app.asking == "Interface language", what="the picker")
        drv.send("\r")                                                      # Enter takes the one marked current
        wait_until(lambda: "Language: English (en) · /language takes one of: en, zh" in drv.out,
                   what="the current language and the choices")
        drv.send("/language klingon\r")
        wait_until(lambda: "use one of: en, zh" in drv.out, what="the refusal")
        assert session.load_settings().get("language") in (None, "en")      # nothing was saved
        drv.quit()
    finally:
        srv.close()


def test_the_language_command_is_listed_translated_and_available_while_the_model_works():
    from freehand import ui
    about = ui.COMMANDS["/language"]
    assert about == "the interface language (English or Simplified Chinese)"
    assert "/language" in ui.Interactive.BUSY_OK          # as /theme: the model working does not block it
    session.save_setting("language", "zh")
    i18n.clear_cache()
    assert i18n.t(about) != about and "语言" in i18n.t(about)
    for name, words in ui.COMMANDS.items():                # every command's words are in the table too
        assert i18n.t(words) != words, name


# ---- /language without a screen: the command itself, so the test runs where prompt_toolkit cannot draw ---------- #
def test_the_language_command_saves_the_choice_and_answers_in_the_chosen_language(tmp_path):
    import io

    from rich.console import Console

    from freehand import ui

    session.save_setting("api_base", "http://127.0.0.1:9/v1")
    d = session.create(tmp_path, interactive=True)
    buf = io.StringIO()
    app = ui.Interactive(d, tmp_path, console=Console(file=buf, width=100, force_terminal=False))
    assert app.command("/language zh") is None
    assert session.load_settings()["language"] == "zh"
    assert "界面语言：简体中文 (zh)" in buf.getvalue()
    app.command("/language zh_CN")                                         # another spelling of the same language
    assert session.load_settings()["language"] == "zh"
    app.command("/language klingon")                                       # refused, nothing changes
    assert "取值只能是：en, zh" in buf.getvalue()      # the refusal, in the language in use
    assert session.load_settings()["language"] == "zh"
    app.command("/language en")
    assert session.load_settings()["language"] == "en"
    assert "Language: English (en)" in buf.getvalue()
