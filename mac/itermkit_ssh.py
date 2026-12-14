"""Fresh SSH sessions avoid reusing a connection after a host alias changes."""
from __future__ import annotations

import fcntl
import glob
import os
import stat
import subprocess
import sys
import time


def _resolve_default_ssh_host() -> str:
    env_h = (os.environ.get("ITERMKIT_SSH_HOST") or "").strip()
    if env_h:
        return env_h
    return ""


def _ensure_private_dir(path: str) -> bool:
    try:
        os.makedirs(path, mode=0o700, exist_ok=True)
        st = os.lstat(path)
    except OSError:
        return False
    if not stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode) or st.st_uid != os.getuid():
        return False
    if (stat.S_IMODE(st.st_mode) & 0o077) != 0:
        try:
            os.chmod(path, 0o700)
        except OSError:
            return False
    return True


def _probe_auth_sock(sock_path: str, uid: int, timeout_s: float = 2.0) -> int:
    if not sock_path or timeout_s <= 0:
        return 0
    try:
        st = os.stat(sock_path)
    except OSError:
        return 0
    if not stat.S_ISSOCK(st.st_mode) or st.st_uid != uid:
        return 0
    env = dict(os.environ, SSH_AUTH_SOCK=sock_path)
    try:
        res = subprocess.run(
            ["ssh-add", "-l"],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=min(2.0, max(0.1, timeout_s)),
        )
        if res.returncode == 0:
            return 2
        if res.returncode == 1:
            return 1
        return 0
    except (OSError, subprocess.TimeoutExpired):
        return 0


def ensure_ssh_auth_sock() -> None:
    deadline = time.monotonic() + 3.5
    uid = os.getuid()
    cur = os.environ.get("SSH_AUTH_SOCK", "")
    ssh_agent_prefix = os.path.expanduser("~/.ssh/agent/")
    fallback_alive = ""
    if cur and not cur.startswith(ssh_agent_prefix):
        sc = _probe_auth_sock(cur, uid, deadline - time.monotonic())
        if sc == 2:
            return
        if sc == 1:
            fallback_alive = cur

    candidates: list[str] = []
    rem = deadline - time.monotonic()
    if rem > 0.1 and sys.platform == "darwin":
        try:
            res = subprocess.run(
                ["/bin/launchctl", "getenv", "SSH_AUTH_SOCK"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=min(1.5, rem),
            )
            val = res.stdout.strip()
            if val and not val.startswith(ssh_agent_prefix):
                candidates.append(val)
        except (OSError, subprocess.TimeoutExpired):
            pass

    for pattern in (
        "/private/var/run/com.apple.launchd.*/Listeners",
        "/private/tmp/com.apple.launchd.*/Listeners",
    ):
        candidates.extend(sorted(glob.glob(pattern)))

    if cur:
        candidates.append(cur)
    candidates.extend(sorted(glob.glob(os.path.expanduser("~/.ssh/agent/s.*"))))

    seen: set[str] = set()
    for sock in candidates:
        rem = deadline - time.monotonic()
        if rem <= 0:
            break
        if sock in seen:
            continue
        seen.add(sock)
        sc = _probe_auth_sock(sock, uid, rem)
        if sc == 2:
            os.environ["SSH_AUTH_SOCK"] = sock
            return
        if sc == 1 and not fallback_alive:
            fallback_alive = sock
    if fallback_alive:
        os.environ["SSH_AUTH_SOCK"] = fallback_alive


def ssh_command(host: str, remote: str) -> list[str]:
    ensure_ssh_auth_sock()
    return [
        "ssh", "-T",
        "-o", "BatchMode=yes",
        "-o", "StrictHostKeyChecking=yes",
        "-o", "ClearAllForwardings=yes",
        "-o", "ForwardAgent=no",
        "-o", "ConnectTimeout=6",
        "-o", "ControlMaster=no",
        "-o", "ControlPath=none",
        "--", host, remote,
    ]


def _pop_ssh_host_arg() -> None:
    i = 1
    while i < len(sys.argv):
        a = sys.argv[i]
        if a == '--':
            break
        if a == '--ssh-host' and i + 1 < len(sys.argv):
            os.environ['ITERMKIT_SSH_HOST'] = sys.argv[i + 1]
            del sys.argv[i:i + 2]
            continue
        if a.startswith('--ssh-host='):
            os.environ['ITERMKIT_SSH_HOST'] = a.split('=', 1)[1]
            del sys.argv[i]
            continue
        i += 1


def diagnostic(source: str, message: str) -> None:
    # Keep only a coarse error category. Filenames and stderr can contain secrets.
    cache = os.path.expanduser("~/.cache/itermkit")
    if not _ensure_private_dir(cache):
        return
    category = next((c for c in ("unresolved", "timed out", "ssh", "clip", "image", "editor",
                                  "upload", "invalid", "permission") if c in message.lower()), "error")
    path = os.path.join(cache, source + ".log")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "a") as out:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if os.fstat(fd).st_size >= 1024 * 1024:
                os.ftruncate(fd, 0)
            print(time.strftime("[%Y-%m-%d %H:%M:%S]"), category, file=out)
    except OSError:
        pass
