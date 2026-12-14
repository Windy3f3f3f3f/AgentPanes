# 从一个窗口开始

按 `⌘O` 打开 Profiles，输入主机别名，双击 Main。看到远端提示符后，切换到项目目录再启动一个 Agent。按 `⌘D` 在右边开第二列，在那里启动另一个 Agent。两列可以跑不同进程。侧边栏文件浏览仍交给 Mac 上的编辑器。

## 怎么选 Profile

| Profiles 里的名字 | 适合做什么 | 对应会话 |
|---|---|---|
| Local Mac · Light / Dark | 处理 Mac 文件，使用本机 shell | 无远端会话 |
| 主机别名 · Main / Main · Dark | 同一组窗格，任选浅色或深色入口 | `main` |
| 主机别名 · Second | 第二个独立工作区，可放到另一块屏幕 | `second` |
| 主机别名 · Sandbox | 练习分屏、验证剪贴板和测试关闭 | `sandbox`，仅隔离会话，不隔离文件权限 |

切换主题前先 Detach。只想多一页时，从当前窗口的 Shell → tmux → New Tmux Tab 建标签页，拖出标签栏就能独立成窗。若按 `⌘T` 出现选择框，请选「新建 tmux 标签页」。选「默认配置文件」可能会回到 Mac。重复点 Main 时，套件会阻止本机对同一别名和会话的第二次连接。换到另一台 Mac 前先在旧 Mac 上 Detach，避免两台电脑争用窗格尺寸。

## 容易混淆的动作

`⌃` 表示 Control，`⌘` 表示 Command，`⌥` 表示 Option，`⇧` 表示 Shift。

| 目的 | 操作 | 会发生什么 |
|---|---|---|
| 左右分列 | `⌘D` 或 `⌃⌘D` | 右侧新增一个 shell。后者由套件绑定。只有同一排全高竖列才自动均分 |
| 上下分屏 | `⇧⌘D` | 当前列多一行，其余列保留 |
| 暂时放大一列 | View → Maximize Active Pane，通常是 `⇧⌘Enter` | 再按一次回到原布局，适合看长输出 |
| 结束一列 | 在目标窗格内右键 → 关闭，或退出 Agent 后在 shell 输入 `exit` | 可能结束该窗格里的任务。关最后一列还可能结束窗口或会话 |
| 暂时离开 | Shell → tmux → Detach | 断开当前连接，服务器继续保留会话。需要保留任务时不要选择 Kill |
| 找回隐藏的窗口 | Shell → tmux → Dashboard | 选中已有会话和窗口，执行 Show。仅在连接确实断开后重新选 Profile |
| 多行输入 | `⇧Enter` 或 `⌥Enter` | 发送扩展换行键。在支持它的 Agent 输入框试打两行，普通 shell 可能需要单独映射 |
| 光标移动 | `⌘←/→`、`⌥←/→` | 跳到行首行尾、按词移动，具体行为取决于前台程序 |
| 贴文字或截图 | `⌘V` | 默认先读图，无图则发文字。有图时交给 Agent 的是图片文件路径，能否显示附件取决于 Agent |
| 只贴图 | `⌘⌥V` 或 `⌃V` | 无图时前者无输出，后者发原始 `Ctrl+V`。原生粘贴模式不接管这些键 |
| 打开链接或文件 | `⌘` 加单击 | 网页在 Mac 浏览器打开，远端文件通过本机编辑器连接所选主机。路径加 `:行:列` 可精确跳转 |

若菜单与快捷键不一致，先在 Shell 菜单找 Split Vertically with Current Profile。如果 `⌃⌘D` 弹出系统查词，请在 macOS 键盘快捷键中检查冲突。触控板双指点按可打开右键菜单。关闭提示随版本和偏好变化，不要把红叉或 `⌘W` 当作安全分离。

## 选择 Agent 显示模式

三个开关彼此独立。Mac 全屏只影响窗口大小。窗格最大化只影响布局。终端界面（TUI）既能把对话直接写进终端历史，也能切换到程序自己管理的全屏缓冲区。多列并排、经常拖动回看历史时优先试内联。想减少频繁重绘时的闪烁，或喜欢程序自己的滚动条，可以试全屏。

在实际运行 Agent 的那台机器操作，先用单次开关试用。改持久设置时合并到现有字段，保留其他配置。

| Agent | 内联，保留终端回滚 | 程序全屏 |
|---|---|---|
| Codex CLI | `codex --no-alt-screen` | `codex -c 'tui.alternate_screen="always"'`。持久配置在 `~/.codex/config.toml` 的 `[tui]` 下设 `alternate_screen`，可选 `auto`、`always`、`never` |
| Claude Code | 在会话中用 `/tui default` | `/tui fullscreen`。先用 `/tui` 查看当前模式，切换可能重启界面 |
| Antigravity CLI（`agy`） | 在 `/config` 选 Rendering Mode 的 native terminal，或 `agy --settings '{"altScreenMode":"default"}'` | `agy --settings '{"altScreenMode":"always"}'`。若版本不同，以本机 `agy --help` 和 `/config` 为准 |

在窗格里可用 `tmux list-panes -F '#{pane_index} #{pane_current_command} alt=#{alternate_on}'` 检查。对话主界面显示 `alt=0` 表示使用正常屏幕，`alt=1` 表示当前使用备用屏幕。帮助页和差异查看器也可能临时切屏。

## 第一次打开会看到什么

连接后若多出一个显示 tmux 控制提示的窗口，那是承载 SSH 连接的网关。不要把它当成多余的 shell 关闭。想让它自动隐藏，可采用下表设置。除了关闭专用 Profile，其他几项都可按习惯选择。

| Settings → General → tmux | 建议 | 作用 |
|---|---|---|
| 专用 tmux Profile | 关闭 | 让分屏继承实际主机的快捷键。3.7.9 出厂默认开启 |
| 新建 tmux 窗口的位置 | 当前窗口中的标签页 | 同组的工作区集中在同一窗口 |
| 自动隐藏网关会话 | 开启 | 保留连接同时隐藏控制提示 |
| 自动恢复暂停的窗格 | 开启 | 减少大量输出后反复手动恢复。若还有暂停横幅，先用横幅的恢复操作 |

以上设置可对照 [iTerm2 3.7.9 的偏好默认值](https://github.com/gnachman/iTerm2/blob/v3.7.9/sources/Settings/iTermPreferences.m#L762-L769)。只改需要的键，不用整份偏好文件覆盖原设置。

## 外观和粘贴偏好

生成的 Profile 使用纯白或深色背景、Menlo 12 和一万行回滚。要贴近紧凑的多列布局，可在 iTerm2 Settings 搜索 Hide scrollbar、Dim inactive split panes、Show pane titles，依次隐藏滚动条、关掉非活动窗格变暗、隐藏窗格标题。这些全局偏好会影响其他窗口，脚本保留用户原值。

在 Settings → General → tmux 检查是否强制所有 tmux 窗格使用同一个专用 Profile。多主机使用时要让窗格继承发起连接的 Profile，并在 Sessions 的 Edit Session 中核对粘贴命令里的 `--ssh-host`。如果窗口里又手动 SSH 到另一台机器，粘贴和点路径仍按原始 Profile 路由。要换目标，请从 Profiles 直接打开最终主机。若要让同一别名指向新主机，先在旧连接里 Detach，再修改别名、验证目标、重新打开 Profile。

截图保存到目标账号的 `~/.cache/itermkit-clips/`。本地 Profile 存在 Mac，远程 Profile 存在 Linux。默认粘贴助手绕过系统的多行粘贴提示，始终用分隔序列传文字。密码提示、`cat > 文件` 和不支持这种粘贴的程序可能把控制字符当成实际输入。此时请用 iTerm2 的 Edit → Paste 或改用原生粘贴。仅在信任的输入框粘贴，想保留 iTerm2 原生确认行为时使用 `--native-paste`。

可查阅 [iTerm2 的 tmux 菜单](https://iterm2.com/documentation-tmux-integration.html)、[动态配置](https://iterm2.com/documentation-dynamic-profiles.html)、[Codex 配置表](https://developers.openai.com/codex/config-reference/)、[Claude Code 命令](https://code.claude.com/docs/zh-CN/commands)和 [Antigravity 设置](https://antigravity.google/docs/settings/?tab=cli)。
