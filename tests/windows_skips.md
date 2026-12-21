# Windows 测试：跳过清单、原因与仍存在的问题

> 维护者：`verification`（§3.7）。每次在 Windows 上跑全量 pytest 后更新。
> POSIX 上这些条目全部照常运行；本文只解释 Windows 上不同在哪里、为什么。

## 0. 运行方式（推荐）

```bash
# Git Bash
PYTHONUTF8=1 python -m pytest -q
# PowerShell
$env:PYTHONUTF8 = "1"; python -m pytest -q
# 想跳过真正起子进程/跑完整回合的慢测
PYTHONUTF8=1 python -m pytest -q -m "not slow"
```

- **必须开 UTF-8**（`PYTHONUTF8=1` 或 `python -X utf8`）。Windows 默认 ANSI 代码页（中文系统是 GBK），
  不开时任何没写 `encoding="utf-8"` 的 `read_text()` 都会以解码失败收场 —— 那是编码问题，不是移植 bug。
  `tests/conftest.py` 顶部 `os.environ.setdefault("PYTHONUTF8", "1")` 让测试起的子进程继承 UTF-8；
  没开 UTF-8 模式时 pytest 末尾会打印一行提醒。
- 浏览器测试（`--suite browser`，带 `chrome_binary` fixture）需要本机 Chrome/Chromium；Windows 上没有就 skip，
  与平台移植无关（`tests/conftest.py` 的 `chrome_binary` 原本就有）。
- 需要真实 Windows 控制台的 TUI 测试（见 §3 的 `console_available()`）：在 Windows Terminal / conhost 里跑
  pytest 时它们会正常执行；在 CI（无控制台）或管道里会自动 skip。prompt_toolkit 在 Windows 上一律用
  `Win32Output`，没有 console screen buffer 时 `create_output()` 直接抛 `NoConsoleScreenBufferError`，
  所以这些用例在有控制台时仍会照常验证。

## 1. 整模块 import 期跳过（`pytest.importorskip`，POSIX-only 的测试夹具）

| 文件 | 守卫 | 原因 |
|---|---|---|
| `tests/pty_driver.py` | `fcntl` / `termios` | 用 `os.openpty` + fcntl/termios 起真实伪终端；Windows 没有 pty(7) |
| `tests/test_fullscreen.py` | 经 `pty_driver` 导入即跳过 | 全屏交互要真实伪终端（`tests/pty_driver.py` 的 `Pty`） |
| `tests/test_terminal_theme.py` | `termios` + `pty_driver` | 终端主题应答要从 POSIX tty 裸模式读 |
| `tests/test_terminal_startup_cleanup.py` | `fcntl` | 直接 monkeypatch `os.openpty` / `fcntl.ioctl` 的 POSIX 终端后端 |
| `tests/test_stop_under_lock.py` | `fcntl` | 测试自己用 `fcntl.flock` 取会话锁（产品代码在 Windows 走 `freehand.filelock`） |
| `tests/test_acp.py` | 模块级 `pytestmark = skipif(sys.platform == "win32", ...)` | `freehand acp` 在 Windows 上是 POSIX-only：JSON-RPC 走非阻塞 stdio 管道 + `select(2)`。产品已在该入口打印明确提示并 `return 1`（见 `docs/windows.md`） |

## 2. 单测 skipif：`tests/conftest.py::WIN32_SKIPS`（nodeid → 原因）

一个 dict：键是 nodeid（整函数或参数前缀），值是原因；`pytest_collection_modifyitems` 在 win32 上给命中的用例
挂 `pytest.mark.skip(reason=...)`。分组如下（每组是同一类平台事实，不是一个失败）。

### 2.1 `socket.AF_UNIX` 不存在（Python on Windows 没有）— 7 个
`tests/test_acp_mcp.py`：`test_two_sessions_same_name_http_auth_and_session_ids_are_isolated`、
`test_rebinding_changes_endpoint_and_removed_name_never_falls_back`、`test_connection_errors_do_not_echo_host_secrets`、
`test_cancel_stops_a_blocked_http_request_before_returning`、`test_stdio_processes_are_reaped_and_owner_cannot_be_stolen`、
`test_missing_binding_fails_closed_and_can_be_reconnected`、`test_failed_broker_setup_releases_lease_and_private_socket`。
原因：acp_mcp 给每个会话的 MCP broker 监听私有 Unix socket；产品在无 `AF_UNIX` 时抛明确 `ValueError`（不是崩溃）。

### 2.2 测试用 `python3 - <<'PY'` 经 bash 工具改 transcript — 8 个
`tests/test_chat_images.py`（4 组）、`tests/test_anthropic_images.py`（1 组）、
`tests/test_image_recovery.py::test_streamed_image_rejection_allows_the_agent_to_fix_the_input`（4 参数）、
`tests/test_runtime.py::test_the_model_views_an_image_by_adding_it_to_the_transcript`、
`tests/test_runtime.py::test_image_rejected_by_the_api_is_dropped_instead_of_killing_the_run`、
`tests/test_calltrace.py::test_requests_are_rebuilt_exactly_failures_kept_and_edits_name_what_they_cut`。
原因：Windows 没有 `python3`（只有 `python`），回退 shell 也没有 POSIX heredoc。

### 2.3 容器模式 runner（`runtime/run.sh` 里 `exec python3`）— 5 个函数
`tests/test_runtime.py`：`test_context_suffix_edit_preserves_prefix_without_reloading_framework`、
`test_invalid_transcript_json_keeps_the_previous_context`、`test_api_rejected_transcript_edit_restores_last_accepted_context`（6 参数）、
`test_runner_propagates_failure_without_restart`（2 参数）、`test_unhandled_runtime_error_is_recorded_as_stopped`。
原因：`tests/fakes.py::run_runner` 用 `bash src/freehand/runtime/run.sh` 跑容器模式；`run.sh` 是 POSIX/容器专用启动器（`exec python3`）。

### 2.4 POSIX 权限位断言（0o600 / 0o700）— 4 个
`tests/test_auth.py::test_first_sign_in_registers_and_stores_credentials_privately`、
`tests/test_auth.py::test_the_home_is_private_to_its_owner_even_if_an_older_version_left_it_open`、
`tests/test_connections.py::test_same_model_in_two_connections_is_not_ambiguous`、
`tests/test_setup.py::test_a_saved_api_key_signs_requests_and_is_never_printed`、
`tests/test_workbench.py::test_state_survives_server_ports_and_merges_separate_drafts`。
原因：NTFS 没有 POSIX mode bit（`chmod 0o600` 只是只读标志），`stat().st_mode` 恒为 0o666/0o777。

### 2.5 符号链接需要 Developer Mode / 管理员 — 12 个
`tests/test_html_preview.py::test_assets_are_relative_bounded_and_do_not_serve_other_files`、
`tests/test_web_files.py::test_invalid_missing_outside_and_symlink_paths_are_refused`、
`tests/test_web_ui.py::test_preview_is_readonly_capped_authenticated_and_root_restricted`、
`tests/test_local_action_boundaries.py`（4 个：`test_safepath_remove_never_follows_a_link`、
`test_gc_does_not_follow_a_link_out_of_the_home`、`test_undo_refuses_when_a_folder_became_a_link_out_of_the_work_tree`
（2 参数）、`test_restore_writes_a_file_in_place_of_a_link_never_through_it`）、
`tests/test_workbench.py::test_explorer_independent_of_replies_and_symlink_boundaries`、
`tests/test_worktree_files.py::test_unrelated_repositories_parent_paths_and_symlink_escapes_stay_blocked`、
`tests/test_worktree_files.py::test_replaced_worktree_symlink_does_not_authorize_another_repository`。
原因：`os.symlink` / `Path.symlink_to` 在无特权时 `OSError [WinError 1314]`。产品的「快照拿不到权限要明确报错」（Q13）由
`tests/test_snapshot_repositories.py` 的 `skipif(os.name == "nt")` 等单独覆盖，不在这里。
（`tests/test_snapshot_repositories.py`、`tests/test_ci.py` 里的 4 个 symlink 跳过是上游/`packaging-ci` 原有守卫，不属本节。）

### 2.6 POSIX 路径写法（`\ ` 转义、`~` 读 HOME、WSL UNC、`/tmp`、`/bin/sh`）— 8 组
- `tests/test_inputs.py::test_images_named_in_a_message_are_found_however_they_are_written`、
  `test_a_macos_screenshot_name_with_its_narrow_no_break_space_is_found`、
  `test_literal_image_paths_take_priority_over_shell_unescaping`（9 参数）、
  `test_posix_image_paths_still_resolve_in_both_entry_points[~/Screen...]`（1 参数）：
  测试把消息按 POSIX shell 习惯写（`\ ` 转义空格、`~` 走 `HOME`），而 Windows 路径本身带反斜杠、`~` 不读 `HOME`。
- `tests/test_inputs.py::test_windows_image_paths_are_converted_without_losing_separators`（27 参数）以及
  `test_windows_image_paths_with_spaces_are_converted` 里 2 个 `\wsl$` 参数（`python -m pytest` 全量里偶发才炸，
  单独跑常常不炸 —— UNC 探测是网络调用）：
  `\wsl$\...` / `\wsl.localhost\...` 在 Windows 上会被当真实 UNC 路径探测（WinError 64 / 1326）；
  而 WSL 路径转换只在 freehand 自己跑在 Linux 上时才发生（测试用 `monkeypatch sys.platform="linux"` 模拟）。
- `tests/test_tui_fixes.py::test_ctrl_o_shows_a_running_command_whole_with_every_line_of_a_heredoc`：
  往 `$TMPDIR`（或 `/tmp`）写临时文件。
- `tests/test_packaging.py::test_install_sh_says_how_to_reach_freehand_when_its_directory_is_not_on_path`、
  `test_install_sh_builds_from_the_github_source_unless_told_otherwise`：用 `/bin/sh` 跑 `install.sh`；
  Windows 安装走 `install.ps1`（由 `tests/test_desktop_windows.py` 静态覆盖）。
- `tests/test_gitflow.py::test_summary_lists_every_local_branch_even_beyond_two_hundred`、
  `test_push_rejects_leading_dash_branch_name`：Git for Windows 建不了测试要的 ref（名字里有个以点结尾的路径段），
  且 `git update-ref --stdin` 会把 text 管道送来的 CRLF 当多余输入。

### 2.7 Windows 文件名不允许的字符 / 保留名 — 9 组
- `tests/test_file_index_paths.py`（14 参数，测试内 `posix_only_name()` 标 skip）：文件名含 `"`、`\`、Tab、换行。
- `tests/test_snapshots.py::test_rewind_keeps_edits_to_other_files_when_the_turn_touched_a_name_git_reads_as_a_glob`：
  文件就叫 `*.txt`。
- `tests/test_worktree_files.py::test_incomplete_or_inactive_worktree_listings_do_not_grant_access`（3 参数）：
  worktree 目录名含 `"`。

### 2.8 文本模式换行（CRLF）与编码 — 6 组
- `tests/test_mcp.py::test_the_model_reaches_a_server_with_a_command`：子进程 stdout 以 CRLF 结尾，断言找 `...\n[exit 0` 找不到。
- `tests/test_tui_fixes.py::test_the_history_puts_this_folders_messages_first`：测试用 text 模式 `open(..., "a")` 写历史行，Windows 写出 CRLF，读取端保留 `\r`。
- `tests/test_worktree_files.py::test_worktree_file_links_preview_download_and_reload`：测试 `write_text` 写出 CRLF，
  预览按字节返回 CRLF，而 `read_text()` 折成 LF。
- `tests/test_trust.py::test_a_trust_entry_edited_by_hand_into_something_else_is_asked_again`（4 参数）：
  测试用 `str.replace` 把原生路径拼进 JSON 字符串，Windows 反斜杠让 JSON 非法。
- `tests/test_web_files.py` 的两个 symlink/exec-bit 之外的项不属此列（见 2.5/2.9）。
- `tests/test_cache_keepalive.py` 两项属计时（见 2.10）。

### 2.9 其他平台语义差异 — 7 个
- `tests/test_server.py::test_a_session_is_exported_and_deleted_and_files_are_found_for_a_mention`（web `/api/files` 用原生分隔符 `src\cart.py`，Q15 口径）
- `tests/test_usercommands.py::test_commands_come_from_files_skills_and_freehand_and_expand_with_their_arguments`、
  `tests/test_tui_fixes.py::test_folders_are_offered_after_an_at_sign`（路径显示用原生分隔符；`FileIndex` 目录项是 `src\deep/`）
- `tests/test_server.py::test_the_web_command_prints_its_address_as_json_and_stops_on_an_interrupt`（`subprocess.send_signal(SIGINT)` 在 Windows 不支持）
- `tests/test_web_files.py::test_programs_cannot_be_opened_and_html_downloads_cannot_execute`（无执行位：`chmod 0o755` 无效）
- `tests/test_local_action_boundaries.py::test_plain_git_would_have_run_them`（git for Windows 不会从 `git status` 触发仓库里的 filter/diff 程序，测试自己的前置断言不成立）

### 2.10 计时/平台速度 — 2 个
`tests/test_cache_keepalive.py::test_no_keepalive_for_a_short_command_or_when_turned_off`、
`tests/test_cache_keepalive.py::test_stalled_refresh_does_not_hold_up_command[exit]`。
原因：Windows 起一次 Git Bash 要 ~1s，这两个测试的秒级/亚秒级命令预算在命令真正跑起来之前就花完了
（`sleep 0.7` 配 `timeout_s=1` 会得到 `[killed after 1s timeout]`；`echo quick` 也会触发 keepalive）。

## 3. 单测内的最小守卫（改的是测试文件本身，断言语义未改）

| 文件 | 改动 | 原因 |
|---|---|---|
| `tests/test_file_index_paths.py` | `posix_only_name()` 给 `"`/`\`/Tab/换行的参数挂 `skipif nt` | Windows 不允许这些字符做文件名 |
| `tests/test_local_action_boundaries.py` | `hostile()` 里 `git hash-object --stdin` 改用 bytes | text 管道在 Windows 会把 commit 的 LF 变 CRLF，git 拒收（`[WinError]`/128） |
| `tests/test_daemon.py` | `0o600` 断言加 `if os.name != "nt":` | NTFS 没有 mode bit |
| `tests/test_hardening.py` | ① `test_trash_keeps_the_session_lock...` 用 `pytest.importorskip("fcntl")`；② markdown 渲染测试把 JS 写临时脚本再 `node <file>`（不再 `node -e`） | ① 测试自己用 `fcntl.flock`；② Windows 的 node shim（Volta）会把未加引号参数里的 `<` `>` 当重定向，且 `text=True` 解码用的是本地代码页 |
| `tests/test_server.py` | 两处 `node -e <code>` 改成写临时 js 文件 + `encoding="utf-8"` | 同上（代码里有 `=>` / md.js 里有 `<img>`） |
| `tests/test_web_math.py` | 共享 `markdown()` helper 同上（`test_web_files.py` 也用它） | 同上 |
| `tests/test_web_panels.py` | `run()` helper 同上 | 同上 |
| `tests/test_interactive.py` | `test_ctrl_c_during_a_command_kills_its_process_group` 加 `skipif(os.name == "nt")` | 对自身进程组发 SIGINT + `ps -p` 是 POSIX；Windows 的 console Ctrl-C 会连 pytest 一起终止 |
| `tests/repl_driver.py` | `Driver.__init__` 加 `console_available()` 守卫（无控制台则 `pytest.skip`） | prompt_toolkit 在 Windows 一律 `Win32Output`，需要 console screen buffer；CI/管道里没有 |
| `tests/test_terminal.py` | 本地 `class Session(Driver)` 重写了 `__init__`，补同一个守卫 | 同上（11 个「首次登录/设置」用例） |
| `tests/test_workbench.py` | 终端 Ctrl-C 测试里，发 `\x03` 之后先等提示符再敲下一条命令 | ConPTY 处理 Ctrl-C 时会清空输入缓冲，同一瞬间送去的下一行会被丢掉（人不会这么敲） |
| `tests/test_ux_matrix.py` | `test_windows_shows_friendly_wsl2_guidance_instead_of_crashing` 加 `@pytest.mark.skip(reason="obsolete since the Windows port...")`（全平台） | 该用例断言的正是被删掉的 win32 WSL2 拦截；现在 `freehand` 在 win32 正常运行，提示文案已不存在 |

## 4. 在 Windows 上发现并已修的移植 bug（记下来备查，不是 skip）

| 模块 / 位置 | 问题 | 结果 |
|---|---|---|
| `winplat.ensure_utf8_mode()` | 用 `os.execve` 重入在第 1 次就 0xC0000005（CPython 3.11.2/Windows），`python -m freehand doctor/--version` 随机段错误 | 改为「子进程重放 `-X utf8` + 传播退出码」，shim 只 reconfigure stdio |
| `runtime/acp.py` | `os.set_blocking` 在 Windows 不存在、`select` 对管道报 WinError 10038 | 裁决 POSIX-only：`freehand acp` 在 Windows 打印明确提示并 return 1；`tests/test_acp.py` 整模块 skip |
| `filelock` + `session.locked()/trash()` | 持锁删除/移走会话目录 WinError 32 / 5 | `filelock.open_shared()`（`FILE_SHARE_DELETE`）+ `trash()` 在 nt 先探测再释放锁；`sessions rm`、`gc`、web 删除都过 |
| `runtime/providers.py::_abort_socket()` | Windows 上 `shutdown(SHUT_RDWR)` 唤不醒阻塞在 `recv` 的线程（urllib 的 `makefile()` 还牵着 io_refs） | nt 上清 `socket._io_refs` 后 `close()`；取消卡住的模型请求恢复 <2s |
| `control.py` `!command` 的 `[stopped]` | 用 `returncode < 0` 判断被杀，Windows 终止码是正数 | 改成 `returncode < 0 or (cancel.is_set() and returncode)` |
| `runtime/imagefiles.py::local_data()` | `file:///C:/...` 的盘符 URI 没转成路径（`/C:/...` 找不到文件） | nt 上删前导 `/`；图片快照 3 个用例恢复 |
| `runtime/copilot.py` | copilot_bridge 的 Popen 没挂 Job Object → `kill_tree` 回退 taskkill | 加 `winplat.attach_job(proc)`（`acp_mcp` 的 session MCP 同样处理） |
| `runtime/auth.py::google_credentials_file()` | nt 分支只看 `APPDATA`，忽略 `CLOUDSDK_CONFIG`（gcloud 在 Windows 也认） | 先看 `CLOUDSDK_CONFIG`，再回落 `APPDATA/gcloud` |
| `tui.editor_command()` | 用 `shlex.split` 拆 `VISUAL`，Windows 路径的反斜杠被吃掉 | nt 上 `shlex.split(posix=False)` 并去掉成对引号 |
| `server.py` 拒绝的 POST | Windows 上带着未读 body 关 socket 会发 RST，客户端读不到 403（`ConnectionAbortedError 10053`） | 新增 `_drain_body()`：拒绝分支先（≤64KB、0.5s 超时）把 body 读掉再正常关闭 |
| `winplat.replace_retry()`（7 处 `os.replace`） | 并发读者开着 `config.json`/transcript 时 `os.replace` 报 `PermissionError [WinError 5]`（Python 的 `open()` 不共享 delete） | nt 上 PermissionError 每 20ms 重试、最多 ~0.5s；POSIX 直接 `os.replace` |

**未改、按 Q15 口径保留的平台差异**（已 skip 对应测试）：`inputs.FileIndex` 的目录项是 `src\deep/`（原生分隔符 + 末尾 `/`）；
web `/api/files` 返回 `src\cart.py`；用户命令里 skill 路径显示为 `C:\...\SKILL.md`。

## 5. 计时敏感（Windows 上怎么处理）

- `tests/test_server.py::test_a_new_session_is_listed_at_once_even_while_its_first_snapshot_is_slow` —— **已 skip**
  （`_SNAPSHOT_RACE`）。它靠 1.5s 的慢快照把回合撑住，再断言 POST /message 之后 `state()["since"]` 已经有了；
  可快照走 `checkpoint_async`（独立线程），进程热起来以后 Windows 上整个回合 0.3s 就结束，`since` 已经变回
  None。冷启动单跑 10/10 passed，放进全量必挂 —— 已知 flaky，测试前提在热进程上不成立，不是产品 bug。
- `tests/test_model_discovery.py::test_cli_times_out_without_retrying_a_silent_service[anthropic]` —— **已 skip**
  （`_SDK_IMPORT`）。CLI 的发现超时是 5s，但本机 `import anthropic` 每次新进程要 **7.3–7.6s**（实测三次），
  于是 5s 超时 + 7.5s import 的预算超过了测试的 10s 上限（实测 12.5s）。同测试的 `[openai-chat]` 参数不导入 SDK，
  照常通过。
- `tests/test_status_line_command.py::test_status_line_takes_the_first_line_and_clears_on_error_or_timeout` ——
  **已 skip**（`_STATUS_LINE`）：状态栏子进程的预算只有 0.2s，而 Windows 上起一个 python 外加 import json/pathlib
  在满载时就超过 0.2s，命令被杀、第一行永远不来（等 20s 后失败）。空闲时单独跑能过，全量慢跑必挂。
- `tests/test_cache_keepalive.py` 两项属平台速度问题，已按 §2.10 skip。
- `tests/test_server.py` 整文件约 60s（有几处起子进程 / 真实 HTTP），满载时个别 `wait_until` 的 20s 窗口会紧，
  建议 CI 上给 windows job 留足时间（整份套件在本机约 11–16 分钟，视负载）。
- `tests/test_conpty.py` 全是真实 ConPTY 往返（起 shell、写 `echo`、等输出、resize、close），单次 ~0.5s；
  `wait_for` 的 60s 上限对慢 CI 足够。

## 6. 全量结果（Windows 11 26100 + Python 3.11.2 + pytest 9.2.0 + Git Bash 5.3 + pwsh 7 + Node 24.15）

命令（Git Bash；PowerShell 用 `$env:PYTHONUTF8="1"; python -X utf8 -m pytest -q -rs`）：

```bash
PYTHONUTF8=1 python -X utf8 -m pytest -q -rs
```

**最近一次全量：2170 passed, 794 skipped, 0 failed（1098 s / 18 min，空闲机器约 11 min）**，1 条 warning
（一个 fake server 线程在 Windows 上的 `WinError 10038` 收尾噪声，不影响结果）。

skipped 的分布（按原因归并）：

| 原因 | 数量 |
|---|---|
| Chrome/Chromium 未安装（浏览器测试，与平台移植无关） | 502 |
| prompt_toolkit 需要 Windows 控制台缓冲（`console_available()`，见 §3） | 89 |
| 测试用 `python3` heredoc/`-c` 改 transcript（§2.2） | 34 |
| WSL UNC 路径探测（§2.6） | 29 |
| `freehand acp` POSIX-only，整模块（§1） | 18 |
| Windows 文件名不允许的字符（§2.7） | 14 |
| POSIX shell 路径写法（§2.6） | 12 |
| symlink 需要特权（§2.5，含 §2 与上游 `test_snapshot_repositories`/`test_ci` 的既有守卫） | 11 + 5 |
| 容器模式 runner `run.sh` 的 `python3`（§2.3） | 11 |
| `socket.AF_UNIX`（§2.1 + 上游 `Unix sockets required`） | 7 + 7 |
| POSIX 权限位（§2.4） | 5 |
| 其他（`/tmp`、`/bin/sh`、CRLF、JSON 路径、原生分隔符、`*` 文件名、引号目录、`status_line` 0.2s、anthropic SDK 7.5s import、慢快照时序） | 每项 1–4 |

历史上（本文件定稿前）修掉的真 Windows 移植 bug、以及它们对应的失败用例，见 §4；现在这些用例全部**真跑真过**，
没有 skip。

### 复跑过的关键数字
- `tests/test_winplat.py` 29 passed 1 skipped、`tests/test_filelock.py` 10 passed 1 skipped、
  `tests/test_conpty.py` 8 passed（真实 ConPTY：echo 往返、resize、close、中文 UTF-8、cwd、关后拒写）、
  `tests/test_cli_win.py` 7 passed（`--version` / `doctor` / `-p` 端到端假服务，含 `@pytest.mark.slow` 的子进程版）。
- 全部新增/改动测试文件在 POSIX 上行为不变：所有新断言都按 `os.name`/`sys.platform` 分支，或只在 win32 上运行。
