# iTerm2 多窗格工作台

在 Mac 上打开一个配置文件，Linux 上的 tmux 负责保留终端会话，iTerm2 把远端窗格画成本机分屏。合盖后只要服务器和会话还在，重新打开同一个配置文件就能接着做。服务器重启、进程退出或主动关闭窗格后，tmux 无法恢复进程。

## 换到另一台 Mac

在 GitHub 选 Code → Download ZIP 并解压，或把仓库克隆到新 Mac。在这台 Mac 上启动能运行终端命令的 Agent，把下面这段发给它。用自己的 SSH 别名替换 `devbox`。只想试本机终端时，删去远端部分即可。新装 iTerm2 先按[偏好清单](references/usage.md)关闭专用 tmux Profile，确保新窗格继承主机的按键。

> 阅读当前目录的 SKILL.md，在这台 Mac 配置 iTerm2。我用 SSH 别名 devbox 登录 Linux，想横排放几个 Agent，保留原生滚屏。先检查两端版本和登录，再分步安装。先用 Sandbox 验证分列、贴图、点文件和重连，别动现有 tmux 会话。最后告诉我怎样从 Profiles 打开、怎样回滚。

[给 Agent 的操作手册](SKILL.md) · [分屏、快捷键与 Agent 显示模式](references/usage.md) · [排障与修复记录](references/troubleshooting.md)

| 想做什么 | 在哪里操作 |
|---|---|
| 打开远端会话 | Mac 上按 `⌘O`，搜索 SSH 别名，先选 Sandbox，日常选 Main |
| 右边再放一列 | 在 tmux 窗格按 `⌘D` 或本套件的 `⌃⌘D`。上下分屏用 `⇧⌘D` |
| 只关当前列 | 确认里面没有要保留的进程，再右键选「关闭」或 Close。选项涉及 Kill 时先看清目标 |
| 保留全部进程，合盖离开 | 选 Shell → tmux → Detach。下次从 Profiles 回到同一台机器的同名会话 |
| 同时跑第二组 | 从 Profiles 选 Second。Main 和 Main · Dark 指向同一个会话 |
| 只用 Mac 本地 shell | 选 Local Mac · Light 或 Dark。这里没有远端持久会话 |

## 哪些文件去哪台机器

```text
Mac 的 Agent 运行 scripts/setup.py
  ├─ mac/          生成本机与每台主机的动态配置，编译剪贴板助手
  └─ SSH 别名      由 Mac 发起，复用用户已有的登录方式
       └─ Linux    server/ 放进当前用户目录，用 tmux -L itermkit 管理会话
```

在真正运行 Agent 的 Linux 账号上装服务端。若经跳板登录容器，请把容器设成最终的 SSH 目标。Agent 在窗格里手动启动。套件不会安装模型、添加凭据、改权限模式或同步历史对话。已有的 tmux 默认服务及其会话保持原状。

## 本地自测

在源码根目录运行 `python3 -B tests/test_kit.py`。测试使用临时家目录、模拟 SSH 和测试图片。Linux 有合适的 tmux 时还会验证控制模式、分屏和分离，Mac 跳过这个 Linux 用例。图形界面的按键和剪贴板仍需按手册在 Sandbox 验收。

## 共享前检查

只分发源码目录或用 `python3 -B scripts/package.py --output "$HOME/Downloads/iterm2-kit.zip"` 生成干净包。脚本只收录列明的源码与文档，拒绝软链、额外文件、二进制、常见密钥和个人路径。可以用 `--deny-file` 在包外提供个人标识词表，每行一个字面片段。扫描后仍应通读改过的内容。

主机别名、动态配置成品、偏好、回滚备份、剪贴板文件和日志都留在各自的家目录。点击远端路径会把路径和用于拼接折行的附近文本发给所选服务器，截图只在触发粘贴时上传。请只对信任的主机使用这些功能。
