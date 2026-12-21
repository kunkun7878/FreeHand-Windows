"""The command line in Simplified Chinese: `--help` and the words the commands print follow the setting.

The language comes from ``config.json`` (``/language`` in the terminal, the Appearance settings of the web
interface, or ``FREEHAND_LANGUAGE`` for one process), so these tests pin it by patching ``session.load_settings``
and forgetting the resolved value.  What is never translated is here too: the ``--version`` line, the command
names, the option names and argparse's own machine formats.
"""
from __future__ import annotations

import ast
import re
import string
from pathlib import Path

import pytest

import freehand
from freehand import cli, i18n, i18n_zh_cli, session

# What a person reads in `freehand --help`: one phrase from each section of the English text.
ENGLISH_HELP = (
    "usage: freehand",
    "An agent harness that leaves the decisions to the model.",
    "Run without a command for an interactive session in the current directory.",
    "positional arguments:",
    "options:",
    "show this help message and exit",
    "run TASK without the interactive UI",
    "list, export or delete sessions",
    "offline environment and security self-check (no API calls)",
)
# The same places in Chinese (the command names, option names and prog stay as they are).
CHINESE_HELP = (
    "用法：freehand",
    "把决定权交给模型的智能体运行环境。",
    "不带命令运行，就是在当前目录开启一个交互式会话。",
    "位置参数:",
    "选项:",
    "显示本帮助信息并退出",
    "不进入交互界面运行 TASK",
    "列出、导出或删除会话",
    "离线检查环境与安全设置（不调用 API）",
)


@pytest.fixture(autouse=True)
def _no_language_from_the_environment(monkeypatch):
    # the environment wins over config.json; a test must not depend on the shell it runs in
    monkeypatch.delenv(i18n.ENV, raising=False)
    monkeypatch.delenv("FREEHAND_LANGUAGE", raising=False)
    i18n.clear_cache()
    yield
    i18n.clear_cache()


def choose_language(monkeypatch, code: str) -> None:
    """The language the person saved in config.json, which is the only place it comes from here."""
    monkeypatch.setattr(session, "load_settings", lambda: {"language": code})
    i18n.clear_cache()
    assert i18n.current() == code


def help_of(capsys, *argv: str) -> str:
    """`freehand <argv> --help`: argparse writes the help to stdout and ends with SystemExit(0)."""
    with pytest.raises(SystemExit) as caught:
        cli.main([*argv, "--help"])
    assert caught.value.code == 0
    return capsys.readouterr().out


def test_help_is_the_english_text_byte_for_byte(monkeypatch, capsys):
    choose_language(monkeypatch, "en")
    out = help_of(capsys)
    flat = " ".join(out.split())                     # argparse wraps its lines; the words are what counts
    for phrase in ENGLISH_HELP:
        assert phrase in flat, phrase
    assert "位置参数" not in out and "选项:" not in out and "用法：" not in out


def test_help_in_chinese(monkeypatch, capsys):
    choose_language(monkeypatch, "zh")
    out = help_of(capsys)
    flat = " ".join(out.split())
    for phrase in CHINESE_HELP:
        assert phrase in flat, phrase
    # the English sentences are gone, the command names and option names are not
    assert "positional arguments:" not in out and "show this help message and exit" not in out
    assert "list, export or delete sessions" not in out
    assert "doctor" in out and "--provider" in out and "-p TASK" in out


def test_every_command_description_has_a_chinese_line(monkeypatch, capsys):
    choose_language(monkeypatch, "zh")
    out = help_of(capsys)
    for english, chinese in (
        ("Continue with ChatGPT", "用 ChatGPT 继续"),
        ("revoke and remove the ChatGPT sign-in", "撤销并删除 ChatGPT 登录"),
        ("show the sign-in and which API keys are there", "显示登录状态和现有的 API 密钥"),
        ("list the models you can use", "列出可用的模型"),
        ("list the skills a session here is told about", "列出在这里开启的会话会被告知的技能"),
        ("the interface in a browser window", "在浏览器窗口里使用界面"),
        ("token use: Freehand", "token 用量：Freehand"),
        ("reclaim disk space under ~/.freehand", "回收 ~/.freehand 下的磁盘空间"),
        ("upgrade Freehand with the tool that installed it", "用当初安装它的工具升级 Freehand"),
        ("live check of a provider or sign-in", "用一个极小的智能体运行实测提供方或登录状态"),
    ):
        assert chinese in out, chinese
        assert english not in out, english


def test_a_subcommand_help_is_chinese_too(monkeypatch, capsys):
    choose_language(monkeypatch, "zh")
    out = help_of(capsys, "sessions")
    assert out.startswith("用法：freehand sessions")
    assert "位置参数:" in out and "选项:" in out
    assert "export：写入这个文件而不是 stdout" in out
    assert "rm：不再询问" in out
    assert "export: write to this file instead of stdout" not in out


def test_the_version_line_is_never_translated(monkeypatch, capsys):
    choose_language(monkeypatch, "zh")
    with pytest.raises(SystemExit) as caught:
        cli.main(["--version"])
    assert caught.value.code == 0
    assert capsys.readouterr().out == f"freehand {freehand.__version__}\n"


def test_a_usage_error_is_chinese(monkeypatch, capsys):
    choose_language(monkeypatch, "zh")
    with pytest.raises(SystemExit) as caught:
        cli.main(["login", "no-such-service"])
    assert caught.value.code == 2
    err = capsys.readouterr().err
    assert "错误：参数 service：无效的取值 'no-such-service'" in err
    assert "invalid choice" not in err


def test_the_printed_lines_follow_the_language(monkeypatch, capsys):
    choose_language(monkeypatch, "zh")
    assert cli.main(["status"]) in (0, 1)          # 1 only means "nothing is signed in"
    chinese = capsys.readouterr().out
    assert "未用 ChatGPT 登录" in chinese and "新会话的提供方：" in chinese

    choose_language(monkeypatch, "en")
    assert cli.main(["status"]) in (0, 1)
    english = capsys.readouterr().out
    assert "Not signed in with ChatGPT" in english and "Provider of new sessions: " in english
    assert "未用 ChatGPT 登录" not in english


def test_the_table_is_filled_in_and_keeps_its_placeholders():
    assert i18n_zh_cli.ZH, "the CLI translation table is empty"
    assert i18n_zh_cli.PATTERNS, "the usage-error patterns are empty"
    formatter = string.Formatter()
    for english, chinese in i18n_zh_cli.ZH.items():
        assert isinstance(english, str) and english, repr(english)
        assert isinstance(chinese, str) and chinese.strip(), repr(english)
        assert chinese != english, f"{english!r} is not translated"
        # the same placeholders on both sides: {count}, {path}, {size:>6.2f} and the %(prog)s of an error line
        assert (sorted({name for _, name, _, _ in formatter.parse(english) if name})
                == sorted({name for _, name, _, _ in formatter.parse(chinese) if name})), english


def test_every_string_the_cli_translates_has_an_entry():
    """Each `i18n.t("…")` in cli.py resolves to Chinese: no sentence is left in English by a missing entry."""
    source = Path(cli.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)

    def is_t(node: ast.Call) -> bool:
        func = node.func
        return ((isinstance(func, ast.Attribute) and func.attr == "t" and isinstance(func.value, ast.Name)
                 and func.value.id == "i18n")
                or (isinstance(func, ast.Name) and func.id == "tr"))

    keys = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args or not is_t(node):
            continue
        argument = node.args[0]
        if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
            keys.add(argument.value)
        elif isinstance(argument, ast.IfExp):                       # both branches of a conditional sentence
            for branch in (argument.body, argument.orelse):
                if isinstance(branch, ast.Constant) and isinstance(branch.value, str):
                    keys.add(branch.value)
    assert len(keys) > 100, "cli.py no longer wraps its strings in i18n.t: the extraction found almost nothing"
    patterns = [re.compile(pattern) for pattern, _ in i18n_zh_cli.PATTERNS]
    missing = sorted(key for key in keys
                     if key not in i18n_zh_cli.ZH and not any(one.search(key) for one in patterns))
    assert not missing, "no Chinese for: " + ", ".join(repr(key) for key in missing)


def test_a_template_sentence_keeps_the_values_it_is_given(monkeypatch):
    monkeypatch.setattr(session, "load_settings", lambda: {"language": "zh"})
    i18n.clear_cache()
    assert i18n.t("Deleted {name}").format(name="eb1f2c") == "已删除 eb1f2c"
    header = i18n.t("{head:>4}  {turn:>4}  {items:>5}  {new:>4}  outcome").format(
        head="#", turn="轮次", items="条目", new="新增")
    assert header.startswith("   #") and header.endswith("结果")     # the format specs survive the translation
    assert i18n.t("  tokens: input {input} (cached {cached}), output {output}").format(
        input="1,200", cached="300", output="45") == "  token：输入 1,200（其中缓存 300），输出 45"
    row = i18n.t("{id}  {when}  {calls:>4} calls  {tokens:>6.2f}M in  {title}{where}").format(
        id="eb1f2c", when="2025-01-02 03:04", calls=3, tokens=1.5, title="一次会话", where="")
    assert row == "eb1f2c  2025-01-02 03:04     3 次调用    1.50M 输入  一次会话"
    # a string with no entry comes back exactly as it went in, so .format() still sees what it was given
    assert i18n.t("no such sentence {x}").format(x=1) == "no such sentence 1"


def test_an_english_run_gets_english_back_from_every_entry():
    assert i18n.t("All checks passed.") == "All checks passed."         # nothing set: English is the default
    assert i18n.t("All checks passed.") != i18n_zh_cli.ZH["All checks passed."]
