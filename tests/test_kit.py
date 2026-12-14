"""Offline regression tests. Each tmux test gets its own HOME and socket directory."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import pty
import runpy
import select
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import setup
import package

CC = ROOT / "mac/itermkit-tmux-cc"
OPEN = ROOT / "mac/itermkit-open"
PASTE = ROOT / "mac/itermkit-paste-image"


class Kit(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="itk-", dir="/tmp")
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.env = dict(HOME=str(self.home), PATH=str(self.home) + ":" + os.environ["PATH"],
                        TMUX_TMPDIR=folder.name, SHELL="/bin/sh", PYTHONDONTWRITEBYTECODE="1",
                        LC_ALL="C.UTF-8", TERM="xterm-256color")

    def executable(self, name, source):
        path = self.home / name
        path.write_text("#!/usr/bin/env python3\n" + source)
        path.chmod(0o700)
        return str(path)

    def call(self, *args, check=True, data=b""):
        return subprocess.run(args, env=self.env, input=data, timeout=20, capture_output=True, check=check)

    def test_dedicated_profile_default(self):
        for prefs in ({}, {"TmuxUsesDedicatedProfile": True}):
            with self.assertRaisesRegex(SystemExit, "dedicated"):
                setup.check_tmux_profile(prefs, True)
        self.assertTrue(setup.check_tmux_profile({"TmuxUsesDedicatedProfile": False}, True))

    def test_profiles(self):
        with patch.object(setup, "LIB", self.home / "space dir"):
            def rendered(host):
                return json.loads(setup.profiles(host))["Profiles"]
            local = rendered("")
            remote = rendered("one")
            all_profiles = local + remote + rendered("two")
            self.assertTrue(all(p["Name"].startswith("AgentPanes · ") for p in all_profiles))
            self.assertEqual(len({p["Guid"] for p in all_profiles}), 10)
            self.assertEqual(remote, rendered("one"))
            self.assertEqual([shlex.split(p["Command"])[-1] for p in remote],
                             ["main", "main", "second", "sandbox"])
            for p in all_profiles:
                self.assertEqual(p["Initial Text"], "")
                self.assertEqual(p["Scrollback Lines"], 10000)
                self.assertEqual(p["Keyboard Map"]["0x64-0x140000"]["Action"], 25)
                self.assertEqual(p["Smart Selection Rules"][0]["precision"], "very_high")
                target = "--local" if p in local else "--ssh-host " + ("one" if p in remote else "two")
                self.assertIn(target, p["Semantic History"]["text"])
                self.assertIn(target, p["Keyboard Map"]["0x76-0x100000"]["Text"])
            self.assertNotIn(b"paste-image", setup.profiles("one", False))
        for bad in ("-bad", "user@host", "a b", "name;echo", ""):
            with self.assertRaises(argparse.ArgumentTypeError):
                setup.profiles(setup.alias(bad))

    def test_gateway_lock_and_release(self):
        self.executable("ssh", r'''
import os,sys
assert "ControlPath=none" in sys.argv and "StrictHostKeyChecking=yes" in sys.argv
assert "itermkit-session" in sys.argv[-1]
sys.stdout.buffer.write(b"\x1bP1000p%begin 1 2 0\r\n")
sys.stdout.buffer.flush()
sys.stdin.buffer.read(1)
sys.stdout.buffer.write(b"%exit\r\n")
''')
        cmd = [CC, "--ssh-host", "one", "main"]
        with subprocess.Popen(cmd, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
            try:
                self.assertTrue(select.select([proc.stdout], [], [], 6)[0])
                self.assertIn(b"%begin", proc.stdout.readline())
                self.assertIn(b"Detach", self.call(*cmd, check=False).stderr)
                self.assertIn("reason=locked", (self.home / ".cache/itermkit/tmux-cc.log").read_text())
                self.assertTrue(self.call(*cmd[:-1], "second").stdout.endswith(b"\x1b\\\x1b[?2004l"))
                self.call(CC, "--ssh-host", "two", "main")
            finally:
                tail = proc.communicate(b"x", timeout=5)[0]
            self.assertEqual(tail, b"%exit\r\n\x1b\\\x1b[?2004l")
        self.call(*cmd)

    def test_network_and_auth(self):
        self.executable("ssh", r'''
import sys
if sys.argv[-1].endswith("main"):
    sys.stdout.buffer.write(b"\x1bP1000p%begin 1 2 0\r\n%output %0 partial")
    sys.stderr.write("Read from remote host hidden: Connection reset by peer")
else:
    sys.stderr.write("Permission denied (publickey)")
sys.exit(255)
''')
        out = self.call(CC, "--ssh-host", "one", "main")
        self.assertTrue(out.stdout.endswith(b"partial\r\n%exit\r\n\x1b\\\x1b[?2004l"))
        self.assertNotIn(b"hidden", out.stdout + out.stderr)
        fail = self.call(CC, "--ssh-host", "one", "second", check=False)
        self.assertEqual(fail.returncode, 255)
        self.assertEqual(fail.stdout, b"")
        self.assertIn(b"Permission denied", fail.stderr)
        log = self.home / ".cache/itermkit/tmux-cc.log"
        self.assertNotIn("hidden", log.read_text())
        self.assertIn("reason=reset", log.read_text())
        self.assertIn("reason=auth", log.read_text())
        self.assertEqual(log.stat().st_mode & 0o777, 0o600)

    def test_local_open_and_paste(self):
        target = self.home / "demo.py"
        target.write_text("pass\n")
        self.assertIn(b"demo.py:3:4", self.call(OPEN, "--local", "--dry-run", "--", str(target)+":3:4").stdout)
        self.assertIn(b"https://example.org/a", self.call(OPEN, "--local", "--dry-run", "--",
                                                        "https://example.org/a").stdout)
        self.env["ITERMKIT_MACOS_CLIP_PNG"] = self.executable("fake-clip", r'''
import sys
if sys.argv[1]=="read":sys.exit(1)
sys.stdout.buffer.write("中文\x1b[201~test".encode())
''')
        text = self.call(PASTE, "--local", "--mode", "cmd-v").stdout
        self.assertEqual(text, b"\x1b[200~" + "中文test".encode() + b"\x1b[201~")
        self.assertEqual(self.call(PASTE, "--local", "--mode", "ctrl-v").stdout, b"\x16")

    def test_click_does_not_send_next_line_to_browser(self):
        path = self.home / "demo.py"
        path.write_text("pass")
        for mode in (["--local"], ["--ssh-host", "test"]):
            result = self.call(OPEN, *mode, "--dry-run", "--", "https://example.org/",
                               "s:\nproject/private.txt")
            self.assertEqual(result.stdout.strip(), b"url\thttps://example.org/")
        opener = ROOT / "server/itermkit-tmux-open-link"

        def query(target, cwd):
            return self.call(opener, "--resolve-request-stdin", check=False,
                             data=json.dumps(dict(target=target, prefix="https://example.org\n",
                                                  cwd=str(cwd), dry_run=True)).encode())
        self.assertIn(b"demo.py\t24", query(str(path) + ":24", self.home).stdout)
        empty = self.home / "empty"
        empty.mkdir()
        self.assertNotEqual(query("demo.py", empty).returncode, 0)
        self.assertNotEqual(query("demo.py", "").returncode, 0)

    def test_active_upgrade_refused(self):
        import manage
        with patch.object(manage, "LIB", self.home), patch.object(manage.runpy, "run_path",
                return_value={"check": lambda: ("tmux", "tmux 3.8", "3.8")}):
            with self.assertRaisesRegex(SystemExit, "active"):
                manage.server("server")
            self.assertEqual(list(self.home.iterdir()), [])

    def test_mac_lifecycle(self):
        import manage
        dp = self.home / "DynamicProfiles"
        dp.mkdir()
        user = dp / "personal.json"
        user.write_bytes(b"{}")
        with patch.object(manage, "STATE", self.home / "state"), patch.object(
                setup, "LIB", self.home / "bin"), patch.object(setup, "DP", dp):
            setup.install_mac(["one"], False)
            first = setup.profile_file("one").read_bytes()
            setup.install_mac(["two"], False)
            second = setup.profile_file("two")
            self.assertTrue(second.exists())
            self.assertEqual(setup.profile_file("one").read_bytes(), first)
            setup.install_mac(["two"], False)
            manage.update("mac")
            self.assertFalse(second.exists())
            self.assertEqual(user.read_bytes(), b"{}")
            self.assertEqual(setup.profile_file("one").read_bytes(), first)
            self.assertFalse(setup.clip_current())
            binary = setup.LIB / "itermkit-clip-png"
            manage.atomic(binary, b"sample", 0o700)
            manage.atomic(setup.LIB / "clip.sha256", setup.clip_tag(b"sample"), 0o600)
            self.assertTrue(setup.clip_current())
            binary.write_bytes(b"changed")
            self.assertFalse(setup.clip_current())

    def test_version_guard(self):
        check = runpy.run_path(str(ROOT / "server/itermkit-session"))["check"]
        # The version policy runs on the Linux side even with a Mac test runner.
        with patch.dict(os.environ, self.env, clear=True), patch.object(sys, "platform", "linux"):
            self.executable("tmux", "print('tmux 3.4')")
            with self.assertRaisesRegex(SystemExit, "old control"):
                check()
            self.executable("tmux", "import sys\nprint('tmux 3.8' if '-V' in sys.argv else '3.4')")
            with self.assertRaisesRegex(SystemExit, "running server"):
                check()

    def test_packaging(self):
        dest = self.home / "kit"
        shutil.copytree(ROOT, dest, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        self.assertEqual(len(package.collect(dest)), len(package.FILES))
        shot = dest / "docs/images/workspace.png"
        approved = shot.read_bytes()
        shot.write_bytes(approved + b"not-reviewed")
        with self.assertRaisesRegex(ValueError, "unreviewed screenshot"):
            package.collect(dest)
        shot.write_bytes(approved)
        extra = dest / ".env"
        extra.write_text("unexpected")
        with self.assertRaises(ValueError):
            package.collect(dest)
        extra.unlink()
        (dest / "README.md").unlink()
        (dest / "README.md").symlink_to(ROOT / "README.md")
        with self.assertRaises(ValueError):
            package.collect(dest)

    def test_rollback_and_drift(self):
        import manage
        file = self.home / "managed"
        file.write_bytes(b"original")
        with patch.object(manage, "STATE", self.home / "state"):
            manifest = {file: (b"new", 0o600)}
            manage.update("test", manifest)
            manage.update("test", manifest)
            file.write_bytes(b"local edit")
            with self.assertRaisesRegex(SystemExit, "Changed"):
                manage.update("test")
            file.write_bytes(b"new")
            manage.update("test")
            self.assertEqual(file.read_bytes(), b"original")

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("tmux"), "Linux with tmux")
    def test_mac_to_linux(self):
        # Mock the transport only. The actual remote tar, scripts, hooks,
        # tmux control protocol, path resolver and rollback run in temporary homes.
        remote = self.home / "linux home"
        remote.mkdir()
        self.executable("ssh", r'''
import os,sys
args=sys.argv[1:]
if "-O" in args:sys.exit(1)
if "-N" in args:sys.exit(0)
assert args[-2]=="build"
assert "StrictHostKeyChecking=yes" in args
assert "ControlPath=none" in args
assert "-T" in args or "-tt" in args
os.environ["HOME"]+="/linux home"
if "-tt" in args:
    # tmux writes control frames to its own terminal. SSH allocates a
    # second PTY and pipes those bytes to the local wrapper's stdout.
    import pty
    sys.exit(os.waitstatus_to_exitcode(pty.spawn(["/bin/sh", "-c", args[-1]])))
os.execv("/bin/sh",["sh","-c",args[-1]])
''')
        with patch.dict(os.environ, self.env, clear=True):
            setup.remote("build", "check")
            setup.remote("build", "server")
            setup.remote("build", "server")
            setup.remote("build", "verify")
        file = self.call(OPEN, "--ssh-host", "build", "--dry-run", "--",
                         "~/.local/lib/itermkit/tmux.conf:2").stdout
        self.assertIn(b"tmux.conf\t2", file)
        self.env["ITERMKIT_MACOS_CLIP_PNG"] = self.executable(
            "fake-clip", "import sys\nopen(sys.argv[2], 'wb').write(b'fake-png')")
        token = self.call(PASTE, "--ssh-host", "build", "--mode", "cmd-v").stdout
        self.assertTrue(token.startswith(b"\x1b[200~"), token)
        files = list((remote / ".cache/itermkit-clips").glob("*.png"))
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].read_bytes(), b"fake-png")
        self.assertEqual(files[0].stat().st_mode & 0o777, 0o600)
        self.check_pty()
        with patch.dict(os.environ, self.env, clear=True):
            setup.remote("build", "undo-server")
        self.assertFalse((remote / ".local/lib/itermkit/tmux.conf").exists())

    def check_pty(self):
        sock = self.home / ("tmux-" + str(os.getuid())) / "itermkit"
        master, slave = pty.openpty()
        proc = subprocess.Popen([CC, "--ssh-host", "build", "sandbox"], stdin=slave, stdout=slave,
                                stderr=slave, env=self.env)
        os.close(slave)
        try:
            buf = b""
            deadline = time.monotonic() + 8
            while b"%end " not in buf and time.monotonic() < deadline:
                if select.select([master], [], [], 1)[0]:
                    buf += os.read(master, 16384)
            self.assertIn(b"\x1bP1000p", buf)
            self.assertIn(b"%end ", buf)
            self.assertTrue(sock.is_socket())
            os.write(master, b"detach-client\n")
            rc = proc.wait(timeout=6)
            if rc:
                try:
                    buf += os.read(master, 16384)
                except OSError:
                    pass
                self.fail((rc, buf[:450], (self.home / ".cache/itermkit/tmux-cc.log").read_text()[:180]))
            status = self.call("tmux", "-S", sock, "list-sessions", "-F", "#{session_name} #{session_attached}")
            self.assertEqual(status.stdout.strip(), b"sandbox 0")
        finally:
            os.close(master)
            if sock.is_socket():
                self.call("tmux", "-S", sock, "kill-server", check=False)
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
