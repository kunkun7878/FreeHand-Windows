"""Simplified Chinese for the command line (cli.py, and the words argparse writes itself).

``ZH`` maps one exact English string to its translation.  The sentences whose parts are named or counted at run
time are written in cli.py as ``{placeholder}`` templates (``i18n.t("... {model} ...").format(model=...)``), so a
single entry covers every value and the placeholders, ``%s`` and ``%(prog)s`` forms, and the ``:>4`` / ``:g``
format specs are kept exactly as they are.  ``PATTERNS`` holds the regular expressions for the usage errors
argparse composes on its own, whose tail is the name of an option or a choice list.

Never translated here: command names, option names (``--model``, ``-p``), environment variables, paths, URLs,
model names, JSON and other machine formats, and the diagnostics of other programs (a failing request, a broken
config file): those are shown as they are.
"""
ZH: dict[str, str] = {
    # ---- argparse: the words Freehand's help is made of ------------------------------------------------- #
    "An agent harness that leaves the decisions to the model. Run without a command for an interactive session "
    "in the current directory.":
        "把决定权交给模型的智能体运行环境。不带命令运行，就是在当前目录开启一个交互式会话。",
    "show program's version number and exit": "显示程序版本号并退出",
    "show this help message and exit": "显示本帮助信息并退出",
    "usage: ": "用法：",
    "positional arguments": "位置参数",
    "options": "选项",
    "optional arguments": "可选参数",
    "%(prog)s: error: %(message)s\n": "%(prog)s：错误：%(message)s\n",
    "run TASK without the interactive UI; activity goes to stderr, the final summary to stdout. "
    "`-p -` reads TASK from standard input":
        "不进入交互界面运行 TASK；过程信息写 stderr，最后的总结写 stdout。`-p -` 从标准输入读取 TASK",
    "with -p: print one JSON event per line on stdout (text, tool_start, tool_end, context_edit, ..., then "
    "result)":
        "配合 -p：在 stdout 上每行打印一个 JSON 事件（text、tool_start、tool_end、context_edit……最后是 result）",
    "continue the most recent session in this directory (with -p: TASK is its next message)":
        "继续本目录最近的一个会话（配合 -p 时，TASK 就是它的下一条消息）",
    "resume a session by ID (prefix), or pick one from this directory":
        "按 ID（前缀即可）恢复会话，或从本目录的会话里挑一个",
    "with --resume or -c: go on in a copy of the session, leaving it as it was":
        "配合 --resume 或 -c：在会话的副本里继续，原会话保持不变",
    "model for this session": "本次会话使用的模型",
    "reasoning effort for this session, among those the model takes (none: thinking off)":
        "本次会话的推理强度，取该模型支持的档位（none：不思考）",
    "the model API: OpenAI Responses (default; ChatGPT sign-in or OPENAI_API_KEY), Anthropic (ANTHROPIC_API_KEY), "
    "Copilot (official SDK), or OpenAI-compatible Chat Completions (--api-base)":
        "模型 API：OpenAI Responses（默认；用 ChatGPT 登录或 OPENAI_API_KEY）、Anthropic（ANTHROPIC_API_KEY）、"
        "Copilot（官方 SDK），或 OpenAI 兼容的 Chat Completions（--api-base）",
    "API base URL, e.g. https://openrouter.ai/api/v1 for --provider openai-chat":
        "API 基址 URL，例如 --provider openai-chat 时用 https://openrouter.ai/api/v1",
    "environment variable that holds the API key": "存放 API 密钥的环境变量名",
    "Continue with ChatGPT (your ChatGPT plan), or save an API key: `login openai`, `login anthropic`, or sign in "
    "with `login copilot`":
        "用 ChatGPT 继续（走你的 ChatGPT 套餐），或保存 API 密钥：`login openai`、`login anthropic`，"
        "或用 `login copilot` 登录",
    "chatgpt (the default) signs in through the browser; openai and anthropic ask for an API key; vertex and "
    "vertex-claude use the Google Cloud sign-in":
        "chatgpt（默认）通过浏览器登录；openai 和 anthropic 询问 API 密钥；vertex 和 vertex-claude "
        "使用 Google Cloud 登录",
    "save a key under this variable's name instead, for a gateway or another service that config.json names "
    "with \"api_key_env\"":
        "改为用这个环境变量名保存密钥，供网关或 config.json 里 \"api_key_env\" 指向的其他服务使用",
    "make this the provider of new sessions": "把它设为新会话使用的提供方",
    "the region of a regional service (bedrock: default AWS_REGION or us-east-1)":
        "区域型服务的区域（bedrock：默认 AWS_REGION 或 us-east-1）",
    "the resource name in an Azure service's address (azure, azure-claude)":
        "Azure 服务地址里的资源名（azure、azure-claude）",
    "the deployment name an Azure service calls the model by": "Azure 服务调用模型时用的部署名",
    "the Google Cloud project of a Vertex AI service (default GOOGLE_CLOUD_PROJECT)":
        "Vertex AI 服务所属的 Google Cloud 项目（默认 GOOGLE_CLOUD_PROJECT）",
    "register another ChatGPT account": "登记另一个 ChatGPT 账号",
    "local callback port (default 1455)": "本地回调端口（默认 1455）",
    "print the sign-in link instead of opening a browser": "打印登录链接，不打开浏览器",
    "copilot: agree, without being asked, that the GitHub sign-in is kept in a file under Freehand's home "
    "instead of the system keychain":
        "copilot：预先同意把 GitHub 登录信息保存在 Freehand 家目录的文件里，而不是系统钥匙串",
    "revoke and remove the ChatGPT sign-in, or remove a saved API key": "撤销并删除 ChatGPT 登录，或删除已保存的 API 密钥",
    "remove the key saved under this variable's name": "删除以这个环境变量名保存的密钥",
    "show the sign-in and which API keys are there": "显示登录状态和现有的 API 密钥",
    "list the models you can use, or sync pricing/context windows": "列出可用的模型，或同步价格和上下文窗口",
    "default: the provider of new sessions": "默认：新会话使用的提供方",
    "refresh models.json context windows and pricing from the model catalog (models.dev)":
        "从模型目录（models.dev）刷新 models.json 的上下文窗口和价格",
    "override the catalog JSON URL for --sync": "为 --sync 指定另一个目录 JSON 的 URL",
    "list, export or delete sessions": "列出、导出或删除会话",
    "session ID (a unique prefix is enough)": "会话 ID（唯一前缀即可）",
    "list sessions from every directory": "列出所有目录下的会话",
    "export: write to this file instead of stdout (.html for a web page)":
        "export：写入这个文件而不是 stdout（.html 输出网页）",
    "export: a self-contained web page instead of Markdown": "export：输出自包含的网页而不是 Markdown",
    "rm: do not ask": "rm：不再询问",
    "what each model call of a session was sent and got back": "一个会话里每次模型调用的输入和返回",
    "session ID (a unique prefix; default: the latest session here)":
        "会话 ID（唯一前缀；默认：本目录最近的会话）",
    "print request N exactly as it was sent (JSON)": "按发出时的原样打印第 N 个请求（JSON）",
    "rebuild every request and check it against its hash": "重建每个请求，并与记录的哈希核对",
    "--request: write to this file instead of stdout": "--request：写入这个文件而不是 stdout",
    "list the skills a session here is told about": "列出在这里开启的会话会被告知的技能",
    "MCP servers: list, add, remove; `tools` and `call` reach one from a command":
        "MCP 服务器：列出、添加、删除；`tools` 和 `call` 可以从命令行访问一个",
    "the servers in config.json": "config.json 里的服务器",
    "add a server: `add NAME -- COMMAND [ARGS...]` or `add NAME --url URL`":
        "添加服务器：`add NAME -- COMMAND [ARGS...]` 或 `add NAME --url URL`",
    "a server reached over HTTP": "通过 HTTP 访问的服务器",
    "a header for --url; ${VAR} is taken from the environment at each call":
        "--url 的请求头；${VAR} 在每次调用时从环境读取",
    "a variable for the server's process; ${VAR} is taken from the environment at each call":
        "服务器进程的环境变量；${VAR} 在每次调用时从环境读取",
    "keep a stdio server running in the background across calls (idle timeout 5 min)":
        "让 stdio 服务器在后台跨调用保持运行（空闲 5 分钟后退出）",
    "after `--`: the command that starts the server": "`--` 之后：启动服务器的命令",
    "remove a server": "删除一个服务器",
    "a server's tools; with a tool's name, its description and input schema":
        "列出服务器的工具；给出工具名时显示它的说明和输入 schema",
    "every tool with its schema, as JSON": "以 JSON 输出所有工具及其 schema",
    "call a tool: `call NAME TOOL '{\"key\": \"value\"}'` (`-` reads the JSON from stdin)":
        "调用工具：`call NAME TOOL '{\"key\": \"value\"}'`（`-` 从标准输入读取 JSON）",
    "seconds to wait for the server (default 120)": "等待服务器的秒数（默认 120）",
    "ACP v1 agent over stdio for editors and other clients":
        "通过 stdio 提供给编辑器和其他客户端的 ACP v1 智能体",
    "the interface in a browser window, served to this machine only":
        "在浏览器窗口里使用界面，只对本机提供服务",
    "port on 127.0.0.1 (default: any free one)": "127.0.0.1 上的端口（默认：任取一个空闲端口）",
    "print the address instead of opening a browser": "打印地址，不打开浏览器",
    "for the desktop app: use the server running in the background, or start one that outlives the app, and "
    "print its address as one JSON line":
        "供桌面应用使用：使用后台已经在跑的服务器，或启动一个不随应用退出的服务器，"
        "并把它的地址作为一行 JSON 打印出来",
    "print the address as one JSON line and open nothing (what the desktop app uses)":
        "把地址作为一行 JSON 打印，不打开任何东西（桌面应用用的方式）",
    "token use: Freehand, and Codex and Claude Code from their local logs":
        "token 用量：Freehand，以及来自本地日志的 Codex 和 Claude Code",
    "period in days (default 7)": "统计天数（默认 7）",
    "one row per tool and model": "按工具和模型各出一行",
    "offline environment and security self-check (no API calls)": "离线检查环境与安全设置（不调用 API）",
    "reclaim disk space under ~/.freehand (old trash, orphan traces, snapshots)":
        "回收 ~/.freehand 下的磁盘空间（旧回收站内容、无主轨迹、快照）",
    "clean trash and outputs older than this many days (default 30)":
        "清理早于这么多天的回收站内容和输出（默认 30）",
    "show what would be removed without deleting anything": "只显示会删掉什么，不真的删除",
    "upgrade Freehand with the tool that installed it (uv, pipx or pip)":
        "用当初安装它的工具升级 Freehand（uv、pipx 或 pip）",
    "live check of a provider or sign-in with a tiny agent run": "用一个极小的智能体运行实测提供方或登录状态",
    "service preset (e.g. gemini, deepseek)": "服务预设（如 gemini、deepseek）",
    "API base URL": "API 基址 URL",
    "environment variable holding the API key": "存放 API 密钥的环境变量名",
    "model slug (default: preset model, or {model} on ChatGPT)": "模型标识（默认：预设模型，ChatGPT 上为 {model}）",
    "reasoning effort (default low)": "推理强度（默认 low）",
    # ---- login, logout, status: what the person is told -------------------------------------------------- #
    "Using ChatGPT plan · Manage usage: {url}": "正在使用 ChatGPT 套餐 · 用量管理：{url}",
    "Saved in {path} (only your account can read it). It is used when {var} is not set in the environment.":
        "已保存到 {path}（只有你的账号能读取）。环境里没有设置 {var} 时就用它。",
    "Name it in the settings that use it: \"api_key_env\": \"{var}\".":
        "在用它的设置里写上名字：\"api_key_env\": \"{var}\"。",
    "New sessions use {label}": "新会话使用 {label}",
    "New sessions use {label} in the project {project}": "新会话使用 {label}，项目为 {project}",
    " (removed the previous provider's {keys} from {path}).": "（已从 {path} 移除上一个提供方的 {keys}）。",
    " Pass --{place}.": " 请指定 --{place}。",
    "{label} API key (not shown): ": "{label} API 密钥（不显示）：",
    "No key given; nothing was saved.": "未提供密钥；没有保存任何内容。",
    "Use it with `freehand {flags}`, or make it the default: `freehand login {service} --default`.":
        "可以这样用它：`freehand {flags}`；也可以把它设为默认：`freehand login {service} --default`。",
    "This is a remote machine: the sign-in ends at 127.0.0.1:{port} here. Forward that port from your own computer "
    "first (ssh -L {port}:127.0.0.1:{port} <this host>), then open the link there.":
        "这是一台远程机器：登录会回到这里的 127.0.0.1:{port}。请先在自己电脑上转发这个端口"
        "（ssh -L {port}:127.0.0.1:{port} <this host>），再到那台电脑上打开链接。",
    "This is a container: the sign-in ends at 127.0.0.1:{port} inside it, which your browser cannot reach. Sign in "
    "on your own machine instead (see docs/container.md), or publish the port.":
        "这是一个容器：登录会回到容器内的 127.0.0.1:{port}，你的浏览器访问不到。请改在自己机器上登录"
        "（见 docs/container.md），或者把这个端口发布出来。",
    "Copilot sign-in needs your agreement to that: pass --allow-plaintext, or use a supported environment token; "
    "see docs/copilot.md.":
        "Copilot 登录需要你先同意这一点：传 --allow-plaintext，或使用受支持的环境变量令牌；见 docs/copilot.md。",
    "Keep the sign-in in that file? [y/N] ": "把登录信息保存在那个文件里？[y/N] ",
    "Nothing was saved.": "没有保存任何东西。",
    "Open {url} and enter code {code}.": "打开 {url}，输入代码 {code}。",
    "Starting the official Copilot runtime (first use may download it).":
        "正在启动官方 Copilot 运行时（首次使用可能要下载）。",
    "GitHub Copilot sign-in was not completed.": "GitHub Copilot 登录未完成。",
    "Copilot sign-in failed: {error}": "Copilot 登录失败：{error}",
    "Signed in with GitHub Copilot as {account}.": "已用 GitHub Copilot 登录，账号 {account}。",
    "your GitHub account": "你的 GitHub 账号",
    "Requests use your Copilot subscription and are subject to its usage limits and billing.":
        "请求走你的 Copilot 订阅，受其用量限制和计费规则约束。",
    "Use `freehand --provider copilot`, or sign in with --default for new sessions.":
        "用 `freehand --provider copilot` 使用它，或加 --default 登录，让它成为新会话的默认。",
    "Sign-in failed: {error}": "登录失败：{error}",
    "Signed in with ChatGPT as {account}.": "已用 ChatGPT 登录，账号 {account}。",
    "Signed in with ChatGPT as {account}": "已用 ChatGPT 登录，账号 {account}",
    "Plan usage was not granted, so Freehand cannot use your ChatGPT plan with this sign-in. Run `freehand login` "
    "again and allow it, or use your own API key (`freehand login openai`).":
        "这次登录没有授予套餐用量权限，Freehand 无法用它使用你的 ChatGPT 套餐。请重新运行 `freehand login` "
        "并允许它，或改用你自己的 API 密钥（`freehand login openai`）。",
    "\nYou're using your ChatGPT plan\nFreehand's requests count toward your ChatGPT plan usage. You can cap "
    "Freehand's weekly share or check your usage at {url}\n":
        "\n你正在使用 ChatGPT 套餐\nFreehand 的请求会算进你的 ChatGPT 套餐用量。你可以限制 Freehand 每周的份额，"
        "或在 {url} 查看用量\n",
    "Copilot sign-out failed: {error}": "Copilot 退出登录失败：{error}",
    "Removed the active Copilot-managed sign-in. Credentials are managed by the official SDK runtime.":
        "已移除当前由 Copilot 管理的登录。凭据由官方 SDK 运行时管理。",
    "Another credential source remains active; check COPILOT_GITHUB_TOKEN, GH_TOKEN and gh auth.":
        "还有别的凭据来源在生效；请检查 COPILOT_GITHUB_TOKEN、GH_TOKEN 和 gh auth。",
    "To revoke authorization, use GitHub Settings > Applications > Authorized OAuth Apps.":
        "要撤销授权，请到 GitHub 的 Settings > Applications > Authorized OAuth Apps 操作。",
    "Removed the saved {name} API key.": "已删除保存的 {name} API 密钥。",
    "No {name} API key is saved.": "没有保存 {name} 的 API 密钥。",
    "Not signed in.": "未登录。",
    "Signed out; the refresh token was revoked.": "已退出登录，刷新令牌已撤销。",
    "Signed out locally, but revocation could not be confirmed. To be sure, disconnect Freehand in ChatGPT "
    "Settings > Security and login > Sign in with ChatGPT.":
        "已在本地退出登录，但无法确认撤销成功。要确保断开，请在 ChatGPT 的 "
        "Settings > Security and login > Sign in with ChatGPT 里断开 Freehand。",
    "Plan usage is not enabled for this sign-in; run `freehand login` again and allow it.":
        "这次登录没有启用套餐用量；请重新运行 `freehand login` 并允许它。",
    "valid for {minutes} min": "有效期还有 {minutes} 分钟",
    "expired": "已过期",
    "Access token: {state} (refreshed automatically)": "访问令牌：{state}（会自动刷新）",
    "Not signed in with ChatGPT (`freehand login`).": "未用 ChatGPT 登录（`freehand login`）。",
    "API key {name}: environment": "API 密钥 {name}：来自环境变量",
    "API key {name}: saved": "API 密钥 {name}：已保存",
    "No API keys (`freehand login openai`, `freehand login anthropic`, or the environment).":
        "没有 API 密钥（`freehand login openai`、`freehand login anthropic`，或环境变量）。",
    "GitHub Copilot: configured (official runtime verifies credentials when used).":
        "GitHub Copilot：已配置（使用时由官方运行时校验凭据）。",
    "Provider of new sessions: {provider}": "新会话的提供方：{provider}",
    " (through the gateway in config.json)": "（经由 config.json 里的网关）",
    "Credentials: {path}": "凭据：{path}",
    # ---- models and check -------------------------------------------------------------------------------- #
    "Could not sync model catalog: {error}": "无法同步模型目录：{error}",
    "Synced {count} model entries into {path}.": "已把 {count} 条模型条目同步到 {path}。",
    "Catalog sync is disabled (`model_catalog_url` is empty/null) or returned no entries.":
        "目录同步已关闭（`model_catalog_url` 为空或 null），或者没有返回任何条目。",
    "Could not list Copilot models: {error}": "无法列出 Copilot 的模型：{error}",
    "This provider has no address of its own: set \"api_base\" in config.json.":
        "这个提供方自己没有地址：请在 config.json 里设置 \"api_base\"。",
    "Set {var}.": "请设置 {var}。",
    "Pass --api-base with the service's address.": "请用 --api-base 给出这个服务的地址。",
    "listing models failed: {error}": "列出模型失败：{error}",
    "{count} models available: {sample}": "可用模型 {count} 个：{sample}",
    "{count} models listed (sample: {sample})": "列出 {count} 个模型（示例：{sample}）",
    "Freehand {version} check: Sign in with ChatGPT as {account}": "Freehand {version} 检查：以 {account} 登录 ChatGPT",
    "Freehand {version} check: {provider} at {base}": "Freehand {version} 检查：{provider}，地址 {base}",
    "  This sends a few small requests on your ChatGPT plan.": "  这会在你的 ChatGPT 套餐上发出几个小请求。",
    "  · model list skipped ({error})": "  · 跳过模型列表（{error}）",
    "Pass --model MODEL (none configured and model list returned none).":
        "请传 --model MODEL（没有配置模型，模型列表也没返回任何模型）。",
    "  model for the run: {model} (reasoning effort {effort})":
        "  本次运行使用的模型：{model}（推理强度 {effort}）",
    "agent run: status {status} after {calls} model calls": "智能体运行：状态 {status}，用了 {calls} 次模型调用",
    "streaming: {completed} completed responses, {total} events":
        "流式传输：{completed} 个完成的响应，共 {total} 个事件",
    "function tool call (bash) accepted and executed": "函数工具调用（bash）被接受并执行了",
    "encrypted reasoning round trip: {detail}": "加密推理往返：{detail}",
    "failed: {error}": "失败：{error}",
    "developer-role status messages accepted ({count} in the transcript)":
        "developer 角色的状态消息被接受（记录里有 {count} 条）",
    "multi-turn tool + status round trip accepted ({calls} model calls)":
        "多轮工具 + 状态往返被接受（{calls} 次模型调用）",
    "  tokens: input {input} (cached {cached}), output {output}":
        "  token：输入 {input}（其中缓存 {cached}），输出 {output}",
    "All checks passed.": "所有检查都通过了。",
    "Some checks failed.": "有检查未通过。",
    "none": "无",
    # ---- trusting a folder, picking a session ------------------------------------------------------------- #
    "Yes, I trust this folder": "是的，我信任这个文件夹",
    "its AGENTS.md and project skills are loaded": "它的 AGENTS.md 和项目技能会被加载",
    "No": "否",
    "its AGENTS.md and project skills are left out": "它的 AGENTS.md 和项目技能不会被加载",
    "Do you trust the files in this folder?": "你信任这个文件夹里的文件吗？",
    "Either way, commands run with your permissions: Freehand has no sandbox. Use a container for code you do not "
    "trust.":
        "无论选哪个，命令都以你的权限运行：Freehand 没有沙箱。你不信任的代码请放到容器里运行。",
    "Resume a session": "恢复一个会话",
    "Esc starts a new session": "按 Esc 开启新会话",
    "No single session matches {session}.": "没有唯一匹配 {session} 的会话。",
    "{session} is ambiguous.": "{session} 有歧义，匹配到多个会话。",
    "No single session matches {session} (see `freehand sessions --all`).":
        "没有唯一匹配 {session} 的会话（见 `freehand sessions --all`）。",
    "No single session matches {session} (see `freehand sessions`).":
        "没有唯一匹配 {session} 的会话（见 `freehand sessions`）。",
    "No earlier session in this directory; starting a new one.": "这个目录里没有之前的会话，开启一个新会话。",
    "No task: give it after -p, or use `-p -` and write it to standard input.":
        "没有任务：请在 -p 之后给出，或用 `-p -` 把任务写到标准输入。",
    "Ignored for a resumed session: {flags}.": "恢复会话时忽略：{flags}。",
    "The interactive session needs a terminal; use `freehand -p \"<task>\"` for scripts.":
        "交互式会话需要终端；脚本里请用 `freehand -p \"<task>\"`。",
    "Forked {before} into {after}.": "已把 {before} 分叉成 {after}。",
    "This folder is not trusted, so its AGENTS.md and project skills are left out. To load them, run `freehand` "
    "here once and trust the folder.":
        "这个文件夹未被信任，所以它的 AGENTS.md 和项目技能没有启用。要启用它们，请在这里运行一次 `freehand` "
        "并信任这个文件夹。",
    # ---- sessions ----------------------------------------------------------------------------------------- #
    "Exported to {path}": "已导出到 {path}",
    "untitled": "未命名",
    "Delete session {name} ({title})? [y/N] ": "删除会话 {name}（{title}）？[y/N] ",
    "No answer; nothing was deleted (use -y).": "没有回答；什么都没有删除（可用 -y）。",
    "Deleted {name}": "已删除 {name}",
    "{id}  {when}  {calls:>4} calls  {tokens:>6.2f}M in  {title}{where}":
        "{id}  {when}  {calls:>4} 次调用  {tokens:>6.2f}M 输入  {title}{where}",
    "No sessions here yet.": "这个目录下还没有会话。",
    "No sessions yet.": "还没有会话。",
    # ---- trace -------------------------------------------------------------------------------------------- #
    "No session here yet (pass a session ID).": "这里还没有会话（请给出会话 ID）。",
    "{name} has no call trace: sessions record one from this version of Freehand on.":
        "{name} 没有调用轨迹：从这版 Freehand 起，会话才会记录调用轨迹。",
    "No request {request}; this session has 1 to {highest}.":
        "没有第 {request} 个请求；这个会话只有第 1 到 {highest} 个。",
    "Request {request} written to {path}": "第 {request} 个请求已写入 {path}",
    " (it does NOT match the recorded hash)": "（它与记录的哈希不一致）",
    "{good} of {total} requests rebuild exactly as sent": "{good}/{total} 个请求能完全按发出时的样子重建",
    "; these do not: {bad}": "；这些不能：{bad}",
    "{name} · {count} requests ({failed} failed) · {edits} context edits · trace {size:.1f} MB":
        "{name} · {count} 个请求（{failed} 个失败）· {edits} 次上下文编辑 · 轨迹 {size:.1f} MB",
    "{head:>4}  {turn:>4}  {items:>5}  {new:>4}  outcome": "{head:>4}  {turn:>4}  {items:>5}  {new:>4}  结果",
    "turn": "轮次",
    "items": "条目",
    "new": "新增",
    "      edit ({when}): {removed} items removed, {added} written, {kept} in the transcript after it":
        "      编辑（{when}）：移除 {removed} 个条目，写入 {added} 个，其后记录里共 {kept} 个",
    "ok · {input} in, {output} out": "成功 · 输入 {input}，输出 {output}",
    "no answer": "无响应",
    "no outcome (cut short)": "没有结果（中途终止）",
    "freehand trace ID --request N prints a request exactly as sent; --verify checks them all.":
        "freehand trace ID --request N 按发出时的原样打印一个请求；--verify 逐个核对全部请求。",
    # ---- skills ------------------------------------------------------------------------------------------- #
    "No skills. A skill is a directory with a SKILL.md that opens with `name:` and `description:`, in:":
        "没有技能。技能是一个带 SKILL.md 的目录，文件开头要有 `name:` 和 `description:`，可以放在：",
    "This folder is not trusted, so its own skills are left out.":
        "这个文件夹未被信任，所以它自己的技能被排除在外。",
    # ---- mcp ---------------------------------------------------------------------------------------------- #
    " (persistent)": "（常驻）",
    "ACP session server": "ACP 会话服务器",
    "No MCP servers. Add one with `freehand mcp add NAME -- COMMAND [ARGS...]` or `freehand mcp add NAME --url URL`.":
        "没有 MCP 服务器。可以用 `freehand mcp add NAME -- COMMAND [ARGS...]` 或 "
        "`freehand mcp add NAME --url URL` 添加一个。",
    "{value} is not NAME=VALUE.": "{value} 不是 NAME=VALUE 的形式。",
    "A server's name is letters, digits, `_`, `.` and `-`.":
        "服务器名只能由字母、数字、`_`、`.` 和 `-` 组成。",
    "Give either --url URL or, after `--`, the command that starts the server.":
        "要么给 --url URL，要么在 `--` 之后给出启动服务器的命令。",
    "Added {server}: {spec}\nNew sessions are told about it; `freehand mcp tools {server}` checks that it answers.":
        "已添加 {server}：{spec}\n新会话会被告知它；`freehand mcp tools {server}` 可以检查它是否响应。",
    "No MCP server is called {server}.": "没有名为 {server} 的 MCP 服务器。",
    "No MCP server is called {server}": "没有名为 {server} 的 MCP 服务器",
    "Removed {server}.": "已删除 {server}。",
    "; there are: {names}.": "；现有：{names}。",
    "; none is set up (`freehand mcp add`).": "；一个也没有设置（`freehand mcp add`）。",
    "The arguments are not valid JSON ({error}).": "参数不是合法的 JSON（{error}）。",
    "The arguments must be a JSON object, e.g. '{\"path\": \"README.md\"}'.":
        "参数必须是一个 JSON 对象，例如 '{\"path\": \"README.md\"}'。",
    "{server} has no tool {tool}; it has: {tools}.": "{server} 没有工具 {tool}；它有：{tools}。",
    "{name}\n{description}\n\nInput schema:\n": "{name}\n{description}\n\n输入 schema：\n",
    "{server} offers no tools.": "{server} 没有提供任何工具。",
    "{server}: {error}": "{server}：{error}",
    # ---- web ---------------------------------------------------------------------------------------------- #
    "Could not listen on 127.0.0.1:{port} ({error}).": "无法在 127.0.0.1:{port} 上监听（{error}）。",
    "Freehand {version} is at {url}\nIt answers this machine only, and only someone with this address. Ctrl-C "
    "stops it.":
        "Freehand {version} 已运行在 {url}\n它只应答本机，而且只有拿到这个地址的人能用。Ctrl-C 结束它。",
    # ---- doctor ------------------------------------------------------------------------------------------- #
    "Freehand {version} doctor ({platform}, Python {python})":
        "Freehand {version} doctor（{platform}，Python {python}）",
    "not found (/undo snapshots disabled)": "未找到（/undo 快照不可用）",
    "neither bash nor sh found on PATH": "PATH 里既没有 bash 也没有 sh",
    "credentials": "凭据",
    "configured": "已配置",
    "not configured — run `freehand login` or set an API key":
        "未配置 —— 运行 `freehand login`，或设置一个 API 密钥",
    "present (permissions are not checked on Windows)": "存在（Windows 上不检查文件权限）",
    "mode {mode}": "权限 {mode}",
    " (too open; run `chmod 600 {path}`)": "（权限太开放；请运行 `chmod 600 {path}`）",
    "proxy": "代理",
    "tools": "工具",
    "unset": "未设置",
    "editor={editor}, clipboard={clip}, node=yes": "编辑器={editor}，剪贴板={clip}，node=有",
    "editor={editor}, clipboard={clip}, node=no": "编辑器={editor}，剪贴板={clip}，node=无",
    "0 B (empty)": "0 B（空）",
    "disk": "磁盘",
    " — run `freehand gc`": " —— 可以运行 `freehand gc`",
    # ---- gc, stats, update -------------------------------------------------------------------------------- #
    "  skipped {label}: it is reached through a link or is not under {home}":
        "  跳过 {label}：它经由链接访问，或不在 {home} 之下",
    "  would remove {label} ({size})": "  将删除 {label}（{size}）",
    "  removed {label} ({size})": "  已删除 {label}（{size}）",
    "  could not remove {label}: {error}": "  无法删除 {label}：{error}",
    "trace/{name} (orphaned)": "trace/{name}（无主）",
    "snapshots/{name} (missing workdir)": "snapshots/{name}（工作目录已不存在）",
    "Would free {size}.": "将释放 {size}。",
    "Freed {size}.": "已释放 {size}。",
    "Nothing to clean (threshold: {days:g} days).": "没有需要清理的东西（阈值：{days:g} 天）。",
    "Token use in the last {days:g} days (Freehand sessions; Codex and Claude Code from their local logs)":
        "最近 {days:g} 天的 token 用量（Freehand 的会话；Codex 和 Claude Code 来自它们的本地日志）",
    "Nothing recorded in this period.": "这段时间没有任何记录。",
    "Freehand {version} runs from a source checkout at {path}; update it with git pull.":
        "Freehand {version} 运行自源码检出目录 {path}；用 git pull 更新它。",
    "Freehand was installed with {tool}, which is not on PATH. Run: {command}":
        "Freehand 是用 {tool} 安装的，但它不在 PATH 里。请运行：{command}",
    "Freehand {version}: {command}": "Freehand {version}：{command}",
    # ---- main: the flags that cannot go together ---------------------------------------------------------- #
    "--provider openai-chat needs --api-base and --model (for example --api-base https://openrouter.ai/api/v1 "
    "--model <model id> --api-key-env OPENROUTER_API_KEY).":
        "--provider openai-chat 需要同时给出 --api-base 和 --model（例如 --api-base "
        "https://openrouter.ai/api/v1 --model <model id> --api-key-env OPENROUTER_API_KEY）。",
    "{model} takes the reasoning effort {efforts}.": "{model} 支持的推理强度有：{efforts}。",
    "The reasoning effort of {model} cannot be set.": "{model} 无法设置推理强度。",
    "give the task once: after -p, or as {first} without -p":
        "任务只能给一次：写在 -p 之后，或不带 -p 时作为 {first} 给出",
}

# argparse composes these itself: the option name, the value and the choice list are put in at run time.
PATTERNS: list[tuple[str, str]] = [
    (r"\Athe following arguments are required: (.*)\Z", r"缺少必需参数：\1"),
    (r"\Aargument (.*): invalid choice: (.*) \(choose from (.*)\)\Z", r"参数 \1：无效的取值 \2（可选：\3）"),
    (r"\Aargument (.*): invalid (.*) value: (.*)\Z", r"参数 \1：\2 类型的值无效：\3"),
    (r"\Aargument (.*): expected one argument\Z", r"参数 \1：需要给出一个值"),
    (r"\Aargument (.*): expected at least one argument\Z", r"参数 \1：至少需要给出一个值"),
    (r"\Ainvalid choice: (.*) \(choose from (.*)\)\Z", r"无效的取值 \1（可选：\2）"),
    (r"\Aunrecognized arguments: (.*)\Z", r"无法识别的参数：\1"),
]
