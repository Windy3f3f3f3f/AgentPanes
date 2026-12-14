#!/usr/bin/env python3
"""Mac-side steps for iTerm2. All server traffic originates here."""
from __future__ import annotations

import argparse
import collections
import copy
import hashlib
import io
import json
from pathlib import Path
import plistlib
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile
import uuid

sys.dont_write_bytecode = True
from manage import ROOT, LIB, SERVER, existing, update
sys.path.insert(0, str(ROOT / "mac"))
from itermkit_ssh import ensure_ssh_auth_sock

DP = Path.home() / "Library/Application Support/iTerm2/DynamicProfiles"
BINS = ("itermkit-tmux-cc", "itermkit-open", "itermkit-paste-image", "itermkit_ssh.py")
REMOTE_STEPS = ("server", "verify", "undo-server")
KEY = "Split Vertically with Current Profile"


def alias(name):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,126}", name):
        raise argparse.ArgumentTypeError("Use a simple Host alias defined in the Mac SSH config.")
    return name


def profile_file(host):
    label = hashlib.sha256(host.encode()).hexdigest()[:16] if host else "local"
    return DP / ("itermkit-" + label + ".json")


def profiles(host="", paste=True):
    theme = json.loads((ROOT / "mac/theme.json").read_text(encoding="utf8"))
    if host:
        alias(host)
    target = "--ssh-host " + host if host else "--local"
    label = host or "Local Mac"
    result = []
    variants = [("Main", "main"), ("Main · Dark", "main"), ("Second", "second"),
                ("Sandbox", "sandbox")] if host else [("Light", ""), ("Dark", "")]
    for name, session in variants:
        p = copy.deepcopy(theme["light"])
        if name.endswith("Dark"):
            p.update(copy.deepcopy(theme["dark"]))
        p["Guid"] = str(uuid.uuid5(uuid.NAMESPACE_URL, f"itermkit:{host}:{name}")).upper()
        p["Name"] = f"AgentPanes · {label} · {name}"
        p["Normal Font"] = "Menlo-Regular 12"
        p["Use Non-ASCII Font"] = False
        p["Transparency"] = 0.0
        p["Blur"] = False
        p["Initial Text"] = ""
        p["Custom Command"] = "Yes" if host else "No"
        if host:
            # The command field is parsed by iTerm2, not a shell. Use a double-quoted path.
            binary = str(LIB / "itermkit-tmux-cc")
            if any(c in binary for c in '\\"\r\n'):
                raise SystemExit("Cannot quote the current home directory for iTerm2.")
            p["Command"] = f'"{binary}" {target} {session}'
        p["Semantic History"] = {
            "action": "raw command",
            "text": shlex.quote(str(LIB / "itermkit-open")) + " " + target
                    + r" --quiet-exit -- \1 '\2' w:\5 p:\3 s:\4",
        }
        keys = p["Keyboard Map"]
        keys["0x64-0x140000"] = {"Action": 25, "Text": KEY + "\n" + KEY}
        if paste:
            helper = shlex.quote(str(LIB / "itermkit-paste-image"))
            for key, mode in (("0x100000", "cmd-v"), ("0x40000", "ctrl-v"), ("0x180000", "cmd-opt-v")):
                keys["0x76-" + key] = {"Action": 35, "Text": f"{helper} {target} --mode {mode}"}
        result.append(p)
    return (json.dumps({"Profiles": result}, indent=2, ensure_ascii=False) + "\n").encode()


def check_tmux_profile(prefs, verify):
    # In iTerm2 3.7.9 the built-in default is YES, even with no preference key.
    if prefs.get("TmuxUsesDedicatedProfile") is not False:
        message = ("Disable the dedicated tmux profile in iTerm2 Settings > General > tmux. "
                   "Confirm the selected host in Edit Session before pasting.")
        if verify:
            raise SystemExit(message)
        print("ACTION: " + message)
        return False
    return True


def mac_check(paste, remote_profiles=False, verify=False):
    if sys.platform != "darwin" or sys.version_info < (3, 9):
        raise SystemExit("Run this step on the Mac with Python 3.9+.")
    info = Path("/Applications/iTerm.app/Contents/Info.plist")
    if not info.is_file():
        raise SystemExit("Install iTerm2 in Applications and launch it once.")
    with info.open("rb") as f:
        print("iTerm2", plistlib.load(f)["CFBundleShortVersionString"])
    if paste:
        subprocess.run(["/usr/bin/xcrun", "--find", "swiftc"], check=True, stdout=subprocess.DEVNULL)
    prefs = subprocess.run(["/usr/bin/defaults", "export", "com.googlecode.iterm2", "-"], capture_output=True)
    data = plistlib.loads(prefs.stdout) if prefs.returncode == 0 else {}
    if remote_profiles:
        check_tmux_profile(data, verify)
    if data.get("LoadPrefsFromCustomFolder"):
        print("WARNING: custom preference location enabled. Verify Dynamic Profiles in the UI.")


def local_files(hosts, paste):
    files = {}
    for name in BINS:
        data = (ROOT / "mac" / name).read_bytes()
        compile(data, name, "exec")
        files[LIB / name] = (data, 0o700)
    opener = ROOT / "server/itermkit-tmux-open-link"
    files[LIB / opener.name] = (opener.read_bytes(), 0o700)
    for host in ["", *hosts]:
        files[profile_file(host)] = (profiles(host, paste), 0o600)
    return files


def clip_tag(blob):
    source = (ROOT / "mac/clip.swift").read_bytes()
    return (hashlib.sha256(source).hexdigest() + " " + hashlib.sha256(blob).hexdigest() + "\n").encode()


def clip_current():
    blob, mode = existing(LIB / "itermkit-clip-png")
    return bool(blob and mode == 0o700 and existing(LIB / "clip.sha256") == (clip_tag(blob), 0o600))


def install_mac(hosts, paste):
    files = local_files(hosts, paste)
    if paste and not clip_current():
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "itermkit-clip-png"
            subprocess.run(["/usr/bin/xcrun", "swiftc", "-O", str(ROOT / "mac/clip.swift"), "-o", str(binary)],
                           timeout=180, check=True)
            blob = binary.read_bytes()
            files = {LIB / binary.name: (blob, 0o700), LIB / "clip.sha256": (clip_tag(blob), 0o600), **files}
    update("mac", files)


def remote(host, action):
    ensure_ssh_auth_sock()
    ssh = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "ForwardAgent=no",
           "-o", "ClearAllForwardings=yes", "-o", "ControlPath=none", "-o", "ConnectTimeout=7", "--", alias(host)]
    if action == "check":
        script = (ROOT / "server/itermkit-session").read_bytes()
        out = subprocess.check_output(ssh + ["python3 -B - --check"], input=script, timeout=22).decode().strip()
        if not re.fullmatch(r"tmux [0-9.]+[a-z]? server=(absent|[0-9.]+[a-z]?)", out):
            raise SystemExit("Unexpected remote output. Silence non-interactive shell startup messages.")
        print(out)
        return
    if action not in REMOTE_STEPS:
        raise ValueError(action)
    # Explicit file list. No Mac preferences, credentials or repository metadata.
    bundle = io.BytesIO()
    with tarfile.open(fileobj=bundle, mode="w:gz") as tar:
        for rel in ["scripts/manage.py"] + ["server/" + n for n in SERVER]:
            content = (ROOT / rel).read_bytes()
            info = tarfile.TarInfo(rel)
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
    command = """set -eu
umask 077
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
tar -xzf - -C "$d"
python3 -B "$d/scripts/manage.py" """ + action
    subprocess.run(ssh + ["sh -c " + shlex.quote(command)], input=bundle.getvalue(), timeout=45, check=True)


def diagnose():
    log = Path.home() / ".cache/itermkit/tmux-cc.log"
    counts = collections.Counter()
    if log.is_file():
        for line in log.read_text(errors="replace").splitlines()[-200:]:
            reason = re.search(r"reason=([a-z]+)", line)
            key = reason[1] if reason else "unknown"
            if " sig=" in line:
                key = "signal"
            elif "pre_handshake" in line:
                key = "handshake-" + key
            elif " rc=0 " in line and "incomplete=True" not in line:
                key = "exit"
            counts[key] += 1
    print("Last events", dict(counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("check", "server", "mac", "verify", "diagnose", "undo-mac", "undo-server"))
    parser.add_argument("--host", action="append", type=alias, default=[], help="SSH alias, repeatable")
    parser.add_argument("--native-paste", action="store_true", help="keep native paste, omit Swift helper")
    args = parser.parse_args()
    hosts = list(dict.fromkeys(args.host))
    paste = not args.native_paste
    if args.step in ("server", "undo-server") and not hosts:
        parser.error("This step requires an explicit --host")
    if args.step == "diagnose":
        return diagnose()
    if sys.platform != "darwin":
        parser.error("Start this workflow on the Mac.")
    if args.step == "undo-mac":
        return update("mac")
    if args.step not in ("server", "undo-server"):
        mac_check(paste, bool(hosts), args.step == "verify")
    if args.step == "mac":
        for host in hosts:
            remote(host, "check")
        return install_mac(hosts, paste)
    if args.step == "verify":
        for path, expected in local_files(hosts, paste).items():
            if existing(path) != expected:
                raise SystemExit("Missing or stale Mac file: " + path.name)
        if paste and not clip_current():
            raise SystemExit("Missing or changed Swift paste helper.")
        print("Mac helpers and profiles OK")
    for host in hosts:
        print(f"{args.step} {host}", flush=True)
        remote(host, args.step)
        if args.step == "verify":
            result = subprocess.check_output([str(LIB / "itermkit-open"), "--ssh-host", host, "--dry-run", "--",
                                              "~/.local/lib/itermkit/tmux.conf:2"], text=True, timeout=30)
            if "/itermkit/tmux.conf\t2" not in result:
                raise SystemExit("Remote path verification failed")
            print("Remote file:line OK")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
