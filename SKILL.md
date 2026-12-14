---
name: agentpanes
description: 在用户的 Mac 上分步配置 AgentPanes，包括 iTerm2 本机终端及通过 SSH 连接的 Linux tmux -CC 工作台。用于换机、多服务器、分屏、粘贴截图、远端文件跳转及睡眠重连排障。
---

# 从这台 Mac 开始

Agent 在用户登录图形桌面的 Mac 上运行。所有命令都在 Mac 发起，当前目录是解压后的套件根目录。命令之间不依赖当前目录时，把下面的 `KIT` 换成实际绝对路径。用户只要本机终端时，省略所有 `--host`、远端步骤和远端验收。

先从已有上下文确定 SSH 别名、目标用户和工作目录，缺少别名时只问最终目标。多跳环境用 Mac 的 SSH 配置处理跳板。需要写当前用户的 Library 和 .local 目录、使用 SSH 身份代理与访问目标网络的权限。不要收集私钥、令牌、完整配置或个人日志。用户只授权检查时，执行到第 1 步即可。

## 1. 检查桌面、工具和目标机

```bash
KIT="$PWD"
HOST=devbox
uname -s
python3 -V
xcode-select -p
ssh -G "$HOST" >/dev/null
python3 -B "$KIT/scripts/setup.py" check --host "$HOST"
```

仅在 Mac 本地核对解析出的目标。系统应为 Darwin，iTerm2 在 Applications 中，双端 Python 至少 3.9。缺 iTerm2 时从[官网](https://iterm2.com/downloads.html)安装，或用已有的 Homebrew 执行 `brew install --cask iterm2`，首次打开一次。截图功能需要 Swift 编译器，缺少时运行 `xcode-select --install` 并等系统安装结束。只要文字粘贴，可在 `check`、`mac`、`verify` 三步都加 `--native-paste`，保留系统粘贴。

首次 SSH 连接请由用户通过可信渠道核对主机指纹，再在 Mac 的普通终端完成登录。脚本要求已知主机和免交互认证。遇到认证失败时在同一个 Mac 账号核对 `ssh-add -l >/dev/null 2>&1` 的退出状态和已有 SSH 配置。不要关闭主机校验。非交互式登录若打印欢迎语，要让 shell 启动文件只对交互终端打印。

检查输出如 `tmux 3.8 server=absent`，表示选中的客户端为 3.8，专用服务尚未启动。服务器优先使用 `~/.local/bin/tmux`，其次使用非交互 SSH 的 PATH。3.4 及以下有控制模式风险，套件在写入前停止。优先选经过测试的 3.8 或更新稳定版。若系统和用户目录各有一个 tmux，或提示客户端与运行中的服务版本不一致，先按[版本排障](references/troubleshooting.md)处理。Mac 本机无需安装 tmux。

### 新 Mac 先核对窗格使用的配置

远端用户在 iTerm2 的 Settings → General → tmux 中关闭“使用专用 tmux Profile”。iTerm2 3.7.9 默认开启，缺少偏好键也会启用。开启后远端窗格可能没有选定主机的粘贴和分屏键。先说明这会影响其他 tmux 连接，已有用户偏好时保留原值记录，按用户选择调整。只读检查出现 `ACTION` 时可以继续准备文件，但远端 `verify` 要等设置生效才能通过。

用户允许用命令行调整且已自行退出 iTerm2 时，Agent 可在 Mac 运行以下两条命令，第一条仅记录这一个键。原先没有此键时，回滚用 `defaults delete com.googlecode.iterm2 TmuxUsesDedicatedProfile`。原先开启时用同一条写命令将 `false` 换回 `true`。不强退应用。

```bash
defaults read com.googlecode.iterm2 TmuxUsesDedicatedProfile
defaults write com.googlecode.iterm2 TmuxUsesDedicatedProfile -bool false
```

同时按[偏好清单](references/usage.md)核对新窗口、隐藏网关和自动恢复。只装本机终端时无需改这些设置。

## 2. 给选定的服务器安装辅助文件

确认目标账号属于用户授权范围后，在 Mac 运行下列命令。每台服务器分别做一次，多个别名实际共用同一账号和家目录时只选一个。

```bash
python3 -B "$KIT/scripts/setup.py" server --host "$HOST"
```

它通过 SSH 发送四个运行文件和临时安装脚本。服务器需要 `sh`、`mktemp`、`tar` 和可写的家目录。运行文件进 `~/.local/lib/itermkit/`。回读应出现 `isolated layout OK: 59+59`。这一步只在临时套接字上测分屏，日常会话由 `tmux -L itermkit` 管理。若专用服务仍在运行，文件一致时只验证。文件有变化时会在写入前停下，等用户正常结束旧任务再更新。此时可以只用 `mac --host` 准备新 Mac 的文件，若已有旧入口便保留它。用相同发行版本接回服务，或按排障手册用普通终端接回，不把版本不一致的结果报成通过。不要重载默认服务，也不要用 `kill-server` 清掉旧任务。

## 3. 在 Mac 生成配置

```bash
python3 -B "$KIT/scripts/setup.py" mac --host "$HOST"
python3 -B "$KIT/scripts/setup.py" verify --host "$HOST"
```

加第二台主机可以在两条命令末尾再写一次 `--host` 和别名。不同别名分文件保存，已配置的其他主机保留。只装本机时运行 `python3 -B "$KIT/scripts/setup.py" mac` 和对应的 `verify`。配置放在 `~/Library/Application Support/iTerm2/DynamicProfiles/`，辅助程序放在 `~/.local/lib/itermkit/`。脚本不改全局偏好、默认 Profile 或已有书签。

检查 `Mac helpers and profiles OK`，有远端时再检查 `Remote file:line OK`。这里仅验证文件内容、服务端分屏和路径解析。让用户在 iTerm2 的 Profiles 菜单看到新配置才算界面加载成功。若偏好中开启了专用 tmux Profile，按[使用说明](references/usage.md)检查继承关系，避免把截图发错主机。

## 4. 先用 Sandbox 验收

只装本机时按 `⌘O` 选 Local Mac，测试本机分列、关闭空白列、文字粘贴和本地文件跳转，然后直接交接。

有远端时在 Mac 上按 `⌘O`，找目标别名的 Sandbox。若当前 Agent 只能用命令行，把界面测试逐项标成待验，留下具体操作，不要代称已经点过。

1. 先在 Edit Session 核对当前窗格继承 Sandbox，粘贴命令里的目标与所选别名一致。若不一致，先停用远端贴图并检查专用 Profile 设置。在空窗格运行 `tmux display-message -p '#{session_name} #{version} #{socket_path}'`，应看到 `sandbox` 和末尾为 `itermkit` 的套接字。先按 `⌘D`，再按 `⌃⌘D`，应得到三列。右键关闭空白的一列，检查剩余两列均宽且进程仍在。再上下拆分，确认布局没有摊平。
2. 打印 `printf '%s\n' "$HOME/.local/lib/itermkit/tmux.conf:2" 'https://example.org/'`。按住 ⌘ 点击第一行，检查编辑器连到同一别名。点第二行应在 Mac 浏览器打开。进入该文件所在目录后另试 `tmux.conf:2`，若相对路径失败，检查工作目录传递。远端编辑器需要本机 VS Code 和 Remote - SSH 或兼容客户端。
3. 在测试对话输入框试中文、`⇧Enter` 和一张无敏感内容的截图，不提交。用原生粘贴时跳过截图。按[显示模式说明](references/usage.md)选择内联或全屏，不需要更改 Agent 权限。
4. 写下窗格内 `echo $$` 的值，选 Shell → tmux → Detach，再从 Profiles 进入同一 Sandbox，确认进程号和布局保留。随后打开 Main，在目标项目目录启动用户选定的 Agent。

## 5. 交接与回滚

报告每台主机使用的别名、两端版本、检查结果、尚未手验的项目和回滚范围。保留敏感值在本机。只回退有问题的那一侧。

```bash
python3 -B "$KIT/scripts/setup.py" undo-mac
python3 -B "$KIT/scripts/setup.py" undo-server --host "$HOST"
```

每条命令回退对应机器最近一次实际变更的整批文件。重跑无变化不会覆盖上次备份。备份在对应家目录的 `~/.local/state/itermkit/`。手工改过文件时先看差异，服务仍有任务时推迟服务端回滚。确认要结束的临时 shell 可逐个 `exit`。日志和截图不随回滚删除。
