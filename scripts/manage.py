"""Atomic updates and single-step rollback for the kit's own files, on either host."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
LIB = Path.home() / ".local/lib/itermkit"
STATE = Path.home() / ".local/state/itermkit"
SERVER = ("itermkit-session", "tmux.conf", "itermkit-tmux-auto-equalize", "itermkit-tmux-open-link")


def atomic(path, data, mode):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".itermkit-", delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), mode)
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def existing(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise SystemExit("Refusing to replace a link or non-file: " + path.name)
    return (path.read_bytes(), stat.S_IMODE(path.stat().st_mode)) if path.exists() else (None, None)


def restore(path, contents, mode):
    if contents is None:
        path.unlink(missing_ok=True)
    else:
        atomic(path, contents, mode)


def update(side, files=None):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if STATE.is_symlink() or STATE.stat().st_uid != os.getuid():
        raise SystemExit("Unsafe backup directory")
    STATE.chmod(0o700)
    manifest = STATE / (side + "-last.json")
    with (STATE / (side + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        undo = files is None
        if undo:
            if not manifest.exists():
                print(side + ": no rollback pending")
                return
            files = {}
            for row in json.loads(manifest.read_text()):
                path = Path(row["path"])
                data, mode = existing(path)
                if data is None or hashlib.sha256(data).hexdigest() != row["sha"] or mode != row["mode"]:
                    raise SystemExit("Changed after deployment, rollback stopped: " + path.name)
                old = Path(row["old"]).read_bytes() if row["old"] else None
                files[path] = (old, row["oldmode"])
        before = {p: existing(p) for p in files}
        changed = [p for p in files if before[p] != files[p]]
        if not changed:
            print(side + ": unchanged")
            return
        if not undo:
            backup = Path(tempfile.mkdtemp(dir=STATE, prefix=side + "-"))
            rows = []
            for i, path in enumerate(changed):
                old, oldmode = before[path]
                copy = backup / str(i)
                if old is not None:
                    atomic(copy, old, 0o600)
                data, mode = files[path]
                rows.append(dict(path=str(path), sha=hashlib.sha256(data).hexdigest(),
                                 mode=mode, old=str(copy) if old is not None else "", oldmode=oldmode))
            snapshot = json.dumps(rows).encode()
            atomic(backup / "manifest.json", snapshot, 0o600)
        applied = []
        try:
            for path in changed:
                restore(path, *files[path])
                applied.append(path)
            if undo:
                manifest.unlink()
            else:
                atomic(manifest, snapshot, 0o600)
        except BaseException:
            for path in reversed(applied):
                restore(path, *before[path])
            raise
        print(f"{side}: {'restored' if undo else 'updated'}={len(changed)}")


def server(action):
    binary, client, live = runpy.run_path(str(ROOT / "server/itermkit-session"))["check"]()
    print(f"{client} server={live}")
    if action == "undo-server":
        if live != "absent":
            raise SystemExit("Dedicated server is active. Leave it intact until work has ended.")
        update("server")
        return
    files = {}
    for name in SERVER:
        data = (ROOT / "server" / name).read_bytes()
        if name != "tmux.conf":
            compile(data, name, "exec")
        files[LIB / name] = (data, 0o600 if name == "tmux.conf" else 0o700)
    if action == "server":
        if live != "absent" and any(existing(p) != v for p, v in files.items()):
            raise SystemExit("Dedicated server is active and files differ. Defer the upgrade.")
        update("server", files)
        if live != "absent":
            print("Existing sessions keep their current settings. No live reload.")
    for path, expected in files.items():
        if existing(path) != expected:
            raise SystemExit("Missing or stale server file: " + path.name)
    # Use a fresh socket even if another client is attached on the same account.
    with tempfile.TemporaryDirectory(prefix="itk-", dir="/tmp") as tmp:
        cmd = [binary, "-S", tmp + "/test.sock", "-f", str(LIB / "tmux.conf")]
        env = dict(os.environ, SHELL="/bin/sh")
        for key in ("TMUX", "TMUX_PANE"):
            env.pop(key, None)

        def run(*args):
            return subprocess.check_output(cmd + list(args), env=env, text=True, timeout=6).strip()

        try:
            run("new-session", "-d", "-s", "check", "-x", "119", "-y", "38", "cat")
            if (run("show-options", "-gv", "history-limit") != "25000"
                    or "itermkit-tmux-auto-equalize" not in run("show-hooks", "-g", "after-split-window")):
                raise SystemExit("Isolated configuration check failed")
            run("split-window", "-hd", "-l", "23", "cat")
            # Verify the actual background hook. Invoking the helper
            # manually here could conceal a missing executable or bad quote.
            deadline = time.monotonic() + 4
            while True:
                widths = list(map(int, run("list-panes", "-F", "#{pane_width}").splitlines()))
                if widths == [59, 59] or time.monotonic() >= deadline:
                    break
                threading.Event().wait(0.05)
            if widths != [59, 59]:
                raise SystemExit("Column balance check failed")
            print("isolated layout OK: 59+59")
        finally:
            subprocess.run(cmd + ["kill-server"], env=env, capture_output=True, timeout=4)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("server", "verify", "undo-server"):
        raise SystemExit("Run setup.py on the Mac.")
    server(sys.argv[1])
