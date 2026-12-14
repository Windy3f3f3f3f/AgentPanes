# AgentPanes

**把 Linux 服务器上的多个 AI Agent，放进 Mac 原生的 iTerm2 分屏。** 左边让 Codex 改代码，中间让 Claude Code 审查，右边盯测试和日志。只滚动你在看的那一栏，复制时也不用绕开隔壁的输出。

[交给 Mac 上的 Agent 配置](SKILL.md) · [按键和显示模式](references/usage.md) · [换机与断线排障](references/troubleshooting.md)

![AgentPanes 在 iTerm2 里显示三个独立的远端窗格。左栏是代码改动，中栏是审查意见，右栏是测试和请求日志。](docs/images/workspace.png)

*实拍于 Mac 的 iTerm2 3.7.9，连接 Linux 上的 tmux 3.8。两个标签页和其中的分屏来自同一组远端 tmux 会话。项目、对话和测试输出为演示数据。*

AgentPanes 负责配置终端、会话和剪贴板。你在各自的窗格里启动 Agent，选择项目、模型和权限。

## 为什么往上翻日志，有时会跟不上手指？

在服务器里运行普通 `tmux attach`，即使分成三列，Mac 收到的仍是一整块终端画面。滚轮进入 tmux 的复制模式后，翻页指令要传到服务器，等它选好历史内容再把画面发回来。网络往返慢时，就容易感觉滚一下、等一下。直接用鼠标横跨多行选字，还可能把旁边一列也选进去。

AgentPanes 使用 [iTerm2 的 tmux 集成](https://iterm2.com/documentation-tmux-integration.html)。服务器上的 tmux 继续保留进程和布局，通过 [控制模式 `-CC`](https://github.com/tmux/tmux/wiki/Control-Mode) 把各窗格的输出分别交给 iTerm2。**已经载入 Mac 的历史可以在本地翻阅、查找和选择。** 新的命令和输出仍要走 SSH。Vim、less 或全屏 Agent 自己接管滚轮时，翻页仍可能要等服务器。

<details>
<summary>看实际翻页效果 · 只在右栏按一次 Shift + Page Up</summary>

![同一个窗口翻页后，右边显示第 25 到 49 条历史请求。左侧补丁、中间审查意见和顶部标签栏保持原位。](docs/images/scrollback.png)

右栏回到了第 25 条请求。翻页前后，左栏的补丁、中栏的审查意见和标签栏逐像素相同。此时服务器上的 tmux 也没有进入复制模式（`pane_in_mode=0`）。这组截图展示的是独立回滚，实际流畅度还取决于输出量和本机负载。

</details>

## 和常见用法比，差别在哪？

| 工作方式 | 谁负责分屏和滚动 | 断线后怎么接回 |
|---|---|---|
| 普通 SSH + tmux | 远端 tmux 画分屏。单独查看某一列的历史通常要进复制模式 | SSH 登录后用 `tmux attach` |
| [VS Code Remote - SSH](https://code.visualstudio.com/docs/remote/ssh) 里再开 tmux | 同一个集成终端里的多列仍由 tmux 绘制。文件树、调试器和终端都在同一窗口 | 在远端终端重新附加到原 tmux 会话 |
| [VS Code 自己拆分终端](https://code.visualstudio.com/docs/terminal/basics#_groups-split-panes) | VS Code 管理多个终端，分别滚动、选字。适合边调试边改文件 | 支持[进程重连和重新启动](https://code.visualstudio.com/docs/terminal/advanced#_persistent-sessions)。重启 shell 时，原任务未必还在 |
| [WezTerm 的 SSH 多路复用](https://wezterm.org/multiplexing.html#ssh-domains) | 也支持本地原生窗格和回滚。远端需要安装兼容的 WezTerm | 重新连接仍在运行的远端 WezTerm 服务 |
| iTerm2 直接连 `tmux -CC` | 已有 Mac 原生标签页和分屏，主机配置和贴图流程由你安排 | 再次通过 SSH 运行 `tmux -CC attach` |
| **AgentPanes** | 用 iTerm2 原生窗格，加上按主机配置、自动均分、截图上传和文件跳转 | 按 `⌘O` 选原主机和会话，连接助手处理断线收尾 |

如果你主要在编辑器里调试，VS Code 自己分屏就很方便。需要在多个系统间共用同一种终端，可以考虑 WezTerm。**如果你用 Mac 同时盯着几个远端 Agent，又想继续在 VS Code 看代码**，可以把终端交给 AgentPanes，点击文件路径时再切回编辑器。

## 从一张截图到一处改动

在 Mac 上按 `⌃⇧⌘4` 截取区域到剪贴板，回到远端 Agent 的输入框按 `⌘V`。助手把图片转成 PNG，通过 SSH 写到所选服务器的私有缓存目录，再把文件路径粘进当前窗格。支持路径附件的 Agent 会把它当成图片。**不用先另存、上传，再手打服务器路径。**

![另一个原生标签页的两个分屏。左侧用示例截图讨论小屏遮挡问题，右侧是复制、粘贴、分屏和接回会话的按键。](docs/images/clipboard.png)

*图中的附件标记和回复是演示内容。实际粘贴的是远端路径，附件如何显示取决于 Agent。*

| 想做什么 | 在 Mac 上怎么做 |
|---|---|
| 复制几行日志给左边的 Agent | 只在右栏拖选，按 `⌘C`，点左栏再按 `⌘V`。纯文字不走图片上传 |
| 只想贴图，不想误贴文字 | 按 `⌥⌘V`。剪贴板没图时不会输入内容 |
| 让编辑器打开报错位置 | 按住 `⌘` 单击路径，例如 `src/checkout.py:24`。相对路径需要正确的工作目录，也可用绝对路径。网址交给 Mac 浏览器 |
| 输入多行提示词 | 在支持扩展换行键的 Agent 里按 `⇧Enter` 或 `⌥Enter`，写完再提交 |
| 临时看清长代码 | 按 `⇧⌘Enter` 放大当前窗格，再按一次恢复 |

需要常翻终端历史，可先试 Codex 的 `--no-alt-screen`、Claude Code 的 `/tui default`，或 agy 的内联模式。全屏和内联的区别见[显示模式说明](references/usage.md#选择-agent-显示模式)。

## 一排放不下，就开第二页

- **加一列**。在当前窗格按 `⌘D` 或 `⌃⌘D`。左右并排的列会重新均分宽度。用 `⇧⌘D` 上下拆分时保留二维布局。
- **加一页**。选 Shell → tmux → New Tmux Tab。按 `⌘T` 出现选择框时选「新建 tmux 标签页」。把标签拖出窗口就能放到另一块屏幕。
- **开另一组任务**。按 `⌘O` 搜索主机别名，选 Second。Main 和 Main · Dark 是同一组会话的两种配色，重复点 Main 不会新开一组。
- **只关一列**。确认任务已结束，在空闲窗格右键选「关闭」。若出现 Kill，先确认目标。关掉最后一个窗格可能结束整个会话。
- **离开但保留任务**。选 Shell → tmux → Detach，回来再从 Profiles 选同一主机的 Main。服务器重启或进程已经退出时，tmux 无法恢复进程。

## 在新 Mac 上配好

需要 Mac 上的 iTerm2、能登录 Linux 的 SSH 别名，以及服务器上的 tmux。截图功能需要 Swift 编译器。服务端推荐用已验证的 tmux 3.8。3.5 至 3.7 请先在 Sandbox 验证，3.4 及以下请先升级。[安装手册](SKILL.md)会分别检查命令版本和已运行的服务。

在 GitHub 选 **Code → Download ZIP** 并解压，或直接克隆仓库。在这台 Mac 上启动能执行终端命令的 Agent，把下面这段发给它。把 `devbox` 换成自己的 SSH 别名。

> 阅读当前目录的 SKILL.md，在这台 Mac 上配置 AgentPanes。我的 Linux 主机别名是 devbox。我想横排放几个 Agent，保留原生滚屏。先检查登录、两端版本和 tmux Profile 继承，再分步安装。先在 Sandbox 验证分列、复制、贴图、文件跳转和重连，保留已有工作会话。最后告诉我怎么打开和回滚。

Mac 主动连接最终运行 Agent 的 Linux 账号。无需服务器反向连接 Mac。新套件用 `tmux -L itermkit` 单独管理会话，原来默认服务中的工作仍从原入口访问。首次使用请按[偏好清单](references/usage.md#第一次打开会看到什么)关闭专用 tmux Profile，让分屏继承所选主机的配置。

## 为长时间使用做的调整

| 常见问题 | AgentPanes 的处理 |
|---|---|
| 多列重连时加载大量历史，界面发卡 | 每个 Profile 配置一万行本地回滚，专用 tmux 服务保留两万五千行。后台队列按顺序写入终端，避免重绘短暂停顿拖住 SSH 读取 |
| 合盖或换网后出现协议弹窗 | 将 SSH 错误与控制流分开，断线时补齐缺失的退出标记。网络恢复后手动重新打开原 Profile，不自动重发输入 |
| 同一会话重复附加 | 按本机、主机别名和会话名加锁。需要第二组时用 Second |
| 换服务器后把截图发错地方 | 贴图和文件解析按 Profile 的 SSH 别名新建连接。若在窗格里手动再跳一台机器，操作仍指向原主机，换目标应重新选择 Profile |

<details>
<summary>隐私、原生粘贴与本地测试</summary>

只在可信主机上开启远端辅助功能。截图存到目标账号的 `~/.cache/itermkit-clips/`，目录权限为 `0700`，图片为 `0600`。点远端文件时会发送路径和用于拼接折行的附近文字。密码提示和不支持粘贴分隔符的程序请用原生粘贴。安装时可以加 `--native-paste`。

运行 `python3 -B tests/test_kit.py` 可在临时目录自测。测试使用模拟 SSH 和测试图片，Linux 有合适的 tmux 时还验证控制模式和分离。真实的按键、剪贴板和窗口行为按手册在 Sandbox 验收。

用 `python3 -B scripts/package.py --output "$HOME/Downloads/AgentPanes.zip"` 打包。脚本只接受列明的文件和三张内容校验通过的演示截图。用 `--deny-file` 可在包外提供私有标识词表，每行一个字面片段。词表只检索文本。GitHub 的 Download ZIP 直接下载仓库内容，不运行本地打包检查。公开提交前请逐张检查截图，并通读改过的内容。

</details>
