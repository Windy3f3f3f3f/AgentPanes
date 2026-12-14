# 换机和断线排障

先在 Mac 上用 `python3 -B scripts/setup.py check --host devbox` 看登录和版本，再用 `python3 -B scripts/setup.py diagnose` 看最近的退出原因统计。示例里的 `devbox` 要换成实际 SSH 别名。只需分享分类、版本和是否通过，日志原文留在本机。

## 出问题先保住正在跑的任务

从 Mac 普通终端查专用服务。即使 iTerm2 连接掉了，服务也可能还在。

```bash
ssh -T devbox 'export PATH="$HOME/.local/bin:$PATH"
tmux -V
tmux -N -L itermkit list-sessions -F "#{session_name} server=#{version} attached=#{session_attached}"
tmux -N -L itermkit list-clients -F "#{session_name} control=#{client_control_mode}"'
```

| 遇到的现象 | 先验证什么 | 下一步 |
|---|---|---|
| “该会话已在本机打开”或“此实例已附加到此会话” | Main 和深色 Main 共用同一会话，旧连接还可能在等待超时 | 先找原窗口和 Dashboard。多开选 New Tmux Tab 或 Second。刚切网时等旧连接退出，保活按约两分钟设置，系统休眠或重传可能更久。必要时在原窗口 Detach，勿删除锁文件 |
| 合盖后弹错或窗口消失 | Mac 的 `~/.cache/itermkit/tmux-cc.log` 中 `reset`、`timeout`、`address`、`offline` 和 `keepalive` 都和 SSH 连接有关。关窗信号或正常退出单列统计 | 网络恢复后重新打开同一 Profile，检查原进程和布局。连接中断时不会自动重发输入 |
| `pre_handshake_rc` 或无窗口 | 跑 `ssh -T -o BatchMode=yes devbox true` 检查退出码。再查账号、代理和主机指纹 | 让普通终端先完成可信登录。若 SSH 只在交互 shell 中可用，检查图形应用能否访问相同密钥代理 |
| 没有 Profile 或主题不对 | 检查是否用当前桌面账号安装，`verify` 是否通过，是否用了自定义偏好目录或专用 tmux Profile | 用 `⌘O` 查别名。先保留任务再按需重开 iTerm2，不要强退 |
| 关闭一列后不均分 | 在目标窗格运行 `tmux show-hooks -g after-kill-pane`，再查是否上下拆分或放大 | 只有全高竖列才自动均分。确认想重排整页后才运行 `tmux select-layout even-horizontal` |
| 贴图无反应或只出现路径 | 确认选的是对应主机的 Profile，没开原生粘贴，`paste.log` 中没有异常，图小于 50 MiB | 先发无敏感内容的小图测试。检查 Agent 是否支持路径附件、能否读取缓存。不要在生产命令行试多行粘贴 |
| 点文件无反应或连错机器 | 按 ⌘ 点击完整绝对路径加行号，检查本机编辑器和 Remote - SSH 对应别名 | 先让编辑器连通该别名。相对路径需要可靠的当前目录。目录未知时先用 `pwd` 生成绝对路径，避免跨项目误开 |

日志里的 `locked` 表示本机重复打开，`stall` 表示终端长时间没有接收新输出，`pty` 表示本地终端写入失败。`handshake-` 表示还没进入控制模式，其中 `auth` 查身份验证，`hostkey` 先核对指纹，`dns` 查别名解析，`route` 查网络和 macOS 的本地网络权限。`none` 表示没有错误文本，`other` 表示尚未归类。

完整网址只打开实际选中的内容。若程序在网址里插入了硬换行，先复制完整网址再打开，避免把下一行的其他内容送给网站。

## 版本排障

旧环境曾在 tmux 3.4 使用控制模式时出现服务进程崩溃，升级到 3.8 后该环境恢复稳定。这里把 3.4 及以下排除在套件支持范围之外。3.5 至 3.7 需要先通过 Sandbox，不能仅凭版本号推断每个发行版补丁的行为。

1. 在 Mac 运行 `ssh -T devbox 'command -v tmux; tmux -V; test ! -x "$HOME/.local/bin/tmux" || "$HOME/.local/bin/tmux" -V'`。这是服务器执行的结果。若已有默认服务，用 `ssh -T devbox 'tmux -N display-message -p "#{version}"'` 单独查看旧服务版本。
2. 若发行版提供合适的版本，按该服务器的维护方式升级。无管理员权限时可从 [tmux 官方发行页](https://github.com/tmux/tmux/releases)选择带 configure 的稳定版发布压缩包，在 Linux 用户目录构建。需要编译器、make、libevent、ncurses 开发文件和 pkg-config。核对来源并解压后，在远端源码目录运行 `./configure --prefix="$HOME/.local" && make -j2 && make install`。先检查该前缀是否已有用户自装版本，避免覆盖他人维护的文件。
3. 回到 Mac 再跑 `check`。替换磁盘上的命令不会升级内存里正在跑的服务。专用服务版本不匹配时，先保留正在运行的任务，等它们结束后正常退出旧窗格，再用新版本打开。不要靠改系统软链、踢掉已有客户端或重启 SSH 服务来处理。
4. 旧 tmux 默认服务、旧配置文件里的会话与 `-L itermkit` 独立。保留旧入口可继续访问旧任务。新 Mac 要接同一组新会话，必须使用同一账号、同一主机和同一套接字。

## 这些检查从哪里来

| 发生顺序 | 观察到的问题 | 由此加入的检查 |
|---|---|---|
| 多列工作区改用原生分屏 | 窄列把长链接和文件路径折成几行 | 网址只打开选中内容，避免把下一行当成网址。折行文件按附近文本拼接，文件由发起点击的 Mac 打开 |
| 控制模式服务崩溃 | 在客户端更新了终端，服务器仍在跑旧 tmux | 分开核对二进制和活动服务版本，保留旧会话 |
| 休眠后恢复连接 | SSH 把报错写进控制流会引起协议弹窗，重连拉取大量历史会拖慢界面 | 单独读取错误流，控制帧顺序写入，限制回滚行数 |
| 试装后布局失效 | 测试把共享服务上的钩子指到临时目录 | 使用专用服务，测试再单独创建临时套接字，验证真实钩子执行 |
| 再次点 Main | 对同一个会话发起第二次连接 | 按主机别名和会话加本机锁，提供 Second 和新建标签页两条路径 |

安装过程不会更改系统网络参数。连接保活只能检测中断，无法保证睡眠、换网或更换地址时维持原 TCP 连接。


### 先接回正在运行的旧服务

遇到版本不匹配时，先在 Mac 的普通终端运行下面的命令。例子假设原来发行版的命令还在 `/usr/bin/tmux`，请换成旧版命令的实际绝对路径。先确认它能列出现有会话，再用第二条附着。它不会新建同名会话，也不会踢掉别的客户端。

```bash
ssh -T devbox '/usr/bin/tmux -N -L itermkit list-sessions -F "#{session_name} #{version}"'
ssh -t devbox '/usr/bin/tmux -N -L itermkit attach-session -t main'
```

临时离开普通 tmux 时按 `Ctrl+B`，松开后再按 `D`。若本意是升级，先保存工作，等任务自然结束后再逐个退出 shell。升级前务必保留匹配旧服务的可执行文件。需要彻底卸载时，在全部套件会话结束后，分别核对各端的 `~/.local/lib/itermkit/`、`~/.local/state/itermkit/` 和两个 `~/.cache/itermkit*` 目录，以及 Mac 动态配置里本套件生成的文件。按备份清单恢复或移走本套件文件，勿清空整个 DynamicProfiles 或其他应用的目录。
