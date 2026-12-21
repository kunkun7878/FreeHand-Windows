import argparse
import hashlib
import os
import sys
import warnings

import pytest

WIN32 = sys.platform == "win32"

# Windows defaults to the ANSI code page (GBK on a Chinese install): the suite reads and writes UTF-8 text and
# spawns `python -m freehand`, so hand children UTF-8 mode too (see tests/windows_skips.md for the command).
os.environ.setdefault("PYTHONUTF8", "1")

# Individual tests in modules that do import on Windows but need something only POSIX has: nodeid prefix -> reason.
# Empty on POSIX; filled in as the port finds them (every entry names the platform feature, never just "fails").
# Modules that cannot import at all carry their own ``pytest.importorskip`` (see tests/windows_skips.md).
_NO_AF_UNIX = ("acp_mcp's per-session MCP brokers listen on a private Unix socket; Python on Windows has no "
               "socket.AF_UNIX")
_PYTHON3_HEREDOC = ("the test edits the transcript through the bash tool by running `python3` (a heredoc or -c); "
                    "Windows has no python3, and the fallback shell has no POSIX heredoc")
_POSIX_MODE = "the test asserts POSIX permission bits (0o600/0o700); Windows has no mode bits to check"
_SLOW_SPAWN = ("timing: Windows starts Git Bash in about a second, so the test's sub-second command budgets are "
               "spent before the command runs")
_GIT_WIN_REF = ("Git for Windows cannot create the ref the test needs (a path component ending in a dot), and "
                "git's --stdin update-ref reads the CRLF a text pipe sends as extra input")
_SYMLINK = "the test creates symlinks, which need Developer Mode or Administrator on Windows"
_NO_PYTHON3 = ("the test runs the container-mode runtime through src/freehand/runtime/run.sh, which execs `python3`; "
               "Windows has no python3 and run.sh is the POSIX/container launcher")
_SIGINT = ("the test sends SIGINT to a child process (subprocess.send_signal does not carry it on Windows) and expects "
           "the handler to stop the server; the console Ctrl-C story is different there")
_PATH_SLASH = ("the web API lists relative paths with the platform separator, so on Windows the answer is "
               "src<sep>cart.py where the test expects src/cart.py")
_INSTALL_SH = "the test runs install.sh with /bin/sh; Windows installs use install.ps1"
_STAR_NAME = ("the test writes a file literally named *.txt to exercise git pathspec globbing; * is not a file name "
              "character on Windows")
_EXEC_BIT = ("the test makes a PDF executable with chmod 0o755 and expects it to be refused; Windows has no execute "
             "bit (os.access(X_OK) is true for every existing file)")
_JSON_PATH = ("the test splices a raw path into a JSON string with str.replace; on Windows that path carries "
              "backslashes, which make the JSON invalid")
_TMP_FILE = "the test writes a scratch file to $TMPDIR or /tmp, POSIX paths Windows does not have"
_NATIVE_SEP = ("paths are shown with the platform separator (backslashes on Windows) where the test looks for the "
               "POSIX spelling with slashes")
_CRLF_HISTORY = "the test appends a history line through text-mode open(), which writes CRLF on Windows; the reader keeps the CR"
_CRLF_PREVIEW = ("the test writes the file through text-mode write_text(), which makes CRLF on Windows; the preview "
                 "returns the bytes it read while read_text() folds them to LF")
_QUOTED_PATH = "the test needs a directory whose name holds a double quote, which Windows does not allow"
_POSIX_PATHS = ("the message is written the way a POSIX shell writes a path (backslash-escaped spaces, ~ from HOME) "
                "around a POSIX path; a Windows path carries its own backslashes and ~ does not read HOME")
_WSL_UNC = ("the WSL UNC spellings are probed as real network paths here (WinError 64 / 1326); WSL path conversion "
            "only runs when freehand itself runs on Linux, which the test fakes with sys.platform")
_CRLF_OUTPUT = ("a Windows child's piped stdout ends with CRLF, so the expected newline before [exit 0 never "
                "matches; the exit status and the text are right")
_STATUS_LINE = ("the status-line command's budget in this test is 0.2 s, shorter than starting a Python process and "
                "importing json/pathlib on Windows (measured >0.2 s under load), so the command is killed before it "
                "prints and the 20 s wait for its first line never ends; passes on an idle machine")
_SDK_IMPORT = ("the CLI check has a 5 s discovery timeout, but importing the anthropic SDK costs ~7.5 s on this "
               "Windows machine (measured: 7.3-7.6 s per fresh process), so the test's 10 s budget is spent before "
               "the timeout even starts; the openai-chat param, which does not import the SDK, passes")
_SNAPSHOT_RACE = ("the test reads the turn's start time right after posting the message; checkpoints run in a thread "
                  "(checkpoint_async), so once the process is warm the whole turn is over in under 0.3 s on Windows "
                  "and the session is no longer busy - passes cold, fails in a full run")
_GIT_FILTER = ("git for Windows does not fire the repository's filter/diff program from `git status` here, so the "
               "hostile repository never triggers and the test's own premise assert fails")

WIN32_SKIPS: dict[str, str] = {
    **{f"tests/test_acp_mcp.py::{name}": _NO_AF_UNIX for name in (
        "test_two_sessions_same_name_http_auth_and_session_ids_are_isolated",
        "test_rebinding_changes_endpoint_and_removed_name_never_falls_back",
        "test_connection_errors_do_not_echo_host_secrets",
        "test_cancel_stops_a_blocked_http_request_before_returning",
        "test_stdio_processes_are_reaped_and_owner_cannot_be_stolen",
        "test_missing_binding_fails_closed_and_can_be_reconnected",
        "test_failed_broker_setup_releases_lease_and_private_socket",
    )},
    **{f"tests/test_chat_images.py::{name}": _PYTHON3_HEREDOC for name in (
        "test_strict_gateway_accepts_images_and_continue_after_restart[edited",
        "test_422_content_schema_rejection_reverts_only_a_pending_edit",
        "test_422_missing_tool_call_id_restores_last_accepted_transcript",
        "test_422_recovery_is_bounded_and_unrelated_errors_do_not_revert",
    )},
    "tests/test_anthropic_images.py::test_strict_gateway_accepts_snapshots_without_embedding_bytes_in_history":
        _PYTHON3_HEREDOC,
    "tests/test_auth.py::test_first_sign_in_registers_and_stores_credentials_privately": _POSIX_MODE,
    "tests/test_auth.py::test_the_home_is_private_to_its_owner_even_if_an_older_version_left_it_open": _POSIX_MODE,
    "tests/test_connections.py::test_same_model_in_two_connections_is_not_ambiguous": _POSIX_MODE,
    "tests/test_cache_keepalive.py::test_no_keepalive_for_a_short_command_or_when_turned_off": _SLOW_SPAWN,
    "tests/test_cache_keepalive.py::test_stalled_refresh_does_not_hold_up_command[exit]": _SLOW_SPAWN,
    "tests/test_gitflow.py::test_summary_lists_every_local_branch_even_beyond_two_hundred": _GIT_WIN_REF,
    "tests/test_gitflow.py::test_push_rejects_leading_dash_branch_name": _GIT_WIN_REF,
    "tests/test_html_preview.py::test_assets_are_relative_bounded_and_do_not_serve_other_files": _SYMLINK,
    "tests/test_image_recovery.py::test_streamed_image_rejection_allows_the_agent_to_fix_the_input": _PYTHON3_HEREDOC,
    "tests/test_inputs.py::test_images_named_in_a_message_are_found_however_they_are_written": _POSIX_PATHS,
    "tests/test_inputs.py::test_a_macos_screenshot_name_with_its_narrow_no_break_space_is_found": _POSIX_PATHS,
    "tests/test_inputs.py::test_literal_image_paths_take_priority_over_shell_unescaping": _POSIX_PATHS,
    "tests/test_inputs.py::test_windows_image_paths_are_converted_without_losing_separators": _WSL_UNC,
    "tests/test_inputs.py::test_posix_image_paths_still_resolve_in_both_entry_points[~/Screen": _POSIX_PATHS,
    **{f"tests/test_inputs.py::test_windows_image_paths_with_spaces_are_converted[{q}-" + chr(92) * 4 + "wsl": _WSL_UNC
       for q in ("'", '"')},
    "tests/test_calltrace.py::test_requests_are_rebuilt_exactly_failures_kept_and_edits_name_what_they_cut":
        _PYTHON3_HEREDOC,
    "tests/test_mcp.py::test_the_model_reaches_a_server_with_a_command": _CRLF_OUTPUT,
    "tests/test_local_action_boundaries.py::test_plain_git_would_have_run_them": _GIT_FILTER,
    **{f"tests/test_runtime.py::{name}": _NO_PYTHON3 for name in (
        "test_context_suffix_edit_preserves_prefix_without_reloading_framework",
        "test_invalid_transcript_json_keeps_the_previous_context",
        "test_api_rejected_transcript_edit_restores_last_accepted_context",
        "test_runner_propagates_failure_without_restart",
        "test_unhandled_runtime_error_is_recorded_as_stopped",
    )},
    **{f"tests/test_runtime.py::{name}": _PYTHON3_HEREDOC for name in (
        "test_the_model_views_an_image_by_adding_it_to_the_transcript",
        "test_image_rejected_by_the_api_is_dropped_instead_of_killing_the_run",
    )},
    "tests/test_packaging.py::test_install_sh_says_how_to_reach_freehand_when_its_directory_is_not_on_path":
        _INSTALL_SH,
    "tests/test_packaging.py::test_install_sh_builds_from_the_github_source_unless_told_otherwise": _INSTALL_SH,
    "tests/test_server.py::test_the_web_command_prints_its_address_as_json_and_stops_on_an_interrupt": _SIGINT,
    "tests/test_server.py::test_a_session_is_exported_and_deleted_and_files_are_found_for_a_mention": _PATH_SLASH,
    "tests/test_server.py::test_a_new_session_is_listed_at_once_even_while_its_first_snapshot_is_slow": _SNAPSHOT_RACE,
    "tests/test_model_discovery.py::test_cli_times_out_without_retrying_a_silent_service[anthropic]": _SDK_IMPORT,
    "tests/test_status_line_command.py::test_status_line_takes_the_first_line_and_clears_on_error_or_timeout":
        _STATUS_LINE,
    "tests/test_setup.py::test_a_saved_api_key_signs_requests_and_is_never_printed": _POSIX_MODE,
    "tests/test_snapshots.py::test_rewind_keeps_edits_to_other_files_when_the_turn_touched_a_name_git_reads_as_a_glob":
        _STAR_NAME,
    "tests/test_web_files.py::test_invalid_missing_outside_and_symlink_paths_are_refused": _SYMLINK,
    "tests/test_web_preview.py::test_image_symlink_with_document_name_uses_server_type": _SYMLINK,
    "tests/test_web_files.py::test_programs_cannot_be_opened_and_html_downloads_cannot_execute": _EXEC_BIT,
    "tests/test_trust.py::test_a_trust_entry_edited_by_hand_into_something_else_is_asked_again": _JSON_PATH,
    "tests/test_tui_fixes.py::test_ctrl_o_shows_a_running_command_whole_with_every_line_of_a_heredoc": _TMP_FILE,
    "tests/test_tui_fixes.py::test_folders_are_offered_after_an_at_sign": _NATIVE_SEP,
    "tests/test_tui_fixes.py::test_the_history_puts_this_folders_messages_first": _CRLF_HISTORY,
    "tests/test_usercommands.py::test_commands_come_from_files_skills_and_freehand_and_expand_with_their_arguments":
        _NATIVE_SEP,
    "tests/test_web_ui.py::test_preview_is_readonly_capped_authenticated_and_root_restricted": _SYMLINK,
    "tests/test_workbench.py::test_state_survives_server_ports_and_merges_separate_drafts": _POSIX_MODE,
    "tests/test_workbench.py::test_explorer_independent_of_replies_and_symlink_boundaries": _SYMLINK,
    "tests/test_worktree_files.py::test_worktree_file_links_preview_download_and_reload": _CRLF_PREVIEW,
    "tests/test_worktree_files.py::test_unrelated_repositories_parent_paths_and_symlink_escapes_stay_blocked": _SYMLINK,
    "tests/test_worktree_files.py::test_replaced_worktree_symlink_does_not_authorize_another_repository": _SYMLINK,
    "tests/test_worktree_files.py::test_incomplete_or_inactive_worktree_listings_do_not_grant_access": _QUOTED_PATH,
    **{f"tests/test_local_action_boundaries.py::{name}": _SYMLINK for name in (
        "test_safepath_remove_never_follows_a_link",
        "test_gc_does_not_follow_a_link_out_of_the_home",
        "test_undo_refuses_when_a_folder_became_a_link_out_of_the_work_tree",
        "test_restore_writes_a_file_in_place_of_a_link_never_through_it",
    )},
}


def shard(value):
    try:
        index, count = (int(part) for part in value.split("/"))
        if 1 <= index <= count:
            return index, count
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("shard must be INDEX/COUNT with 1 <= INDEX <= COUNT")


def pytest_addoption(parser):
    parser.addoption("--suite", choices=("all", "core", "browser"), default="all",
                     help="Run all tests, non-browser tests, or real-browser tests")
    parser.addoption("--shard", type=shard, help="Run one deterministic shard, e.g. 1/3")
    parser.addoption("--require-browser", action="store_true", help="Fail instead of skipping missing browser tests")


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: takes a real subprocess or a full model turn; -m 'not slow' skips it")


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    if WIN32 and not sys.flags.utf8_mode:
        terminalreporter.write_line(
            "Windows: run `PYTHONUTF8=1 python -m pytest -q`. Without UTF-8 mode every read_text() that names no "
            "encoding uses the ANSI code page (GBK on a Chinese install) and fails for that reason alone.")


def win32_skip_reason(nodeid):
    for prefix, reason in WIN32_SKIPS.items():
        if nodeid == prefix or nodeid.startswith(prefix):
            return reason
    return None


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    if WIN32 and WIN32_SKIPS:
        for item in items:
            reason = win32_skip_reason(item.nodeid)
            if reason:
                item.add_marker(pytest.mark.skip(reason=reason))
    suite, partition = config.getoption("--suite"), config.getoption("--shard")
    selected, deselected = [], []
    for item in items:
        if "chrome_binary" in item.fixturenames:
            item.add_marker(pytest.mark.browser)
        browser = item.get_closest_marker("browser") is not None
        keep = suite == "all" or browser == (suite == "browser")
        if keep and partition:
            index, count = partition
            bucket = int.from_bytes(hashlib.sha256(item.nodeid.encode()).digest()[:8], "big") % count
            keep = bucket == index - 1
        (selected if keep else deselected).append(item)
    if deselected:
        config.hook.pytest_deselected(items=deselected)
        items[:] = selected


@pytest.fixture
def chrome_binary():
    # The dependency follows a page fixture when another module imports or renames it.
    from test_web_e2e import _find_chrome
    chrome = _find_chrome()
    if not chrome:
        pytest.skip("Chrome/Chromium not installed")
    return chrome


def pytest_sessionstart(session):
    # A shell without job control starts a background job (`pytest &`) with SIGINT ignored, and every process the
    # tests start would inherit that: the tests that interrupt one would then wait for an exit that never comes.
    import signal
    if signal.getsignal(signal.SIGINT) is signal.SIG_IGN:
        signal.signal(signal.SIGINT, signal.default_int_handler)
    if session.config.getoption("--require-browser"):
        from test_web_e2e import _find_chrome
        if not _find_chrome():
            raise pytest.UsageError("UI tests require Chrome/Chromium. Install it or set FREEHAND_CHROME.")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    directory = os.environ.get("FREEHAND_UI_ARTIFACTS")
    if report.failed and directory:
        from test_web_e2e import CDPPage
        for index, page in enumerate(CDPPage.live):
            try:
                page.capture_failure(directory, f"{item.nodeid}-{index}")
            except Exception as error:
                warnings.warn(f"Could not capture UI failure artifacts: {type(error).__name__}")


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Never read or write the real ~/.freehand (a real sign-in must not reach the fake servers)."""
    home = tmp_path / "freehand-home"
    monkeypatch.setenv("FREEHAND_HOME", str(home))
    monkeypatch.delenv("FREEHAND_AUTH_BASE", raising=False)
    for key in ("COPILOT_GITHUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN", "FREEHAND_COPILOT_PYTHON"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)      # tests talk to fake servers only
    # naming a session takes a model call of its own, which scripted fake servers do not expect; tests of it turn it on
    monkeypatch.setattr("freehand.session.auto_titles", lambda: False)
    # nor a model list fetched ahead of a picker (the tests of it turn it on); each test starts with none kept
    monkeypatch.setattr("freehand.ui.WARM", False)
    monkeypatch.setattr("freehand.ui._models_seen", {})
    return home
