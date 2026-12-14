#!/usr/bin/env python3
"""Build a reproducible archive with reviewed screenshots. No Git or network operations."""
import argparse
import hashlib
from pathlib import Path
import re
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]
# These are the only reviewed screenshots. Reject replacements, including metadata changes.
SCREENSHOTS = {
    "docs/images/workspace.png": "0b263f02d20cb9a33384051136fda798554f18146176e05ef517e740ff6ae696",
    "docs/images/scrollback.png": "d567d162206e972cb20f573c83ff2df9ec283be46d2003507bdef68d97a7e654",
    "docs/images/clipboard.png": "93d10fbdaaa7da98de26d7a25ef4384f851a890e2a0f39fbcf4025b54cd4079d",
}
FILES = (
    *SCREENSHOTS,
    ".gitignore", "README.md", "SKILL.md",
    "references/usage.md", "references/troubleshooting.md",
    "scripts/manage.py", "scripts/setup.py", "scripts/package.py",
    "server/itermkit-session", "server/itermkit-tmux-auto-equalize",
    "server/itermkit-tmux-open-link", "server/tmux.conf",
    "mac/clip.swift", "mac/itermkit-open", "mac/itermkit-paste-image",
    "mac/itermkit-tmux-cc", "mac/itermkit_ssh.py", "mac/theme.json",
    "tests/test_kit.py",
)
RULES = (
    r"/(?:Users|home|srv|root)/[a-zA-Z0-9_.-]+",
    r"[a-zA-Z0-9._+-]+@[A-Za-z0-9.-]+\.[a-zA-Z]{2,}",
    r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])",
    r"\b(?:sk-|gh[pousr]_|github_pat_|AKIA)[A-Za-z0-9_-]{16,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|ssh-(?:rsa|ed25519) [a-zA-Z0-9+/]{30,}",
    r"https?://[^\s/]+:[^\s/]+@",
)


def collect(root, deny=()):
    collected = {}
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        if name == ".git" and path.is_dir() and not path.is_symlink():
            continue
        if name.startswith(".git/"):
            continue
        if path.is_symlink():
            raise ValueError("link in source tree")
        if path.is_dir():
            continue
        if name not in FILES or not path.is_file() or path.stat().st_size > 1024 * 1024:
            raise ValueError("unexpected file in source tree")
        data = path.read_bytes()
        if name in SCREENSHOTS:
            if hashlib.sha256(data).hexdigest() != SCREENSHOTS[name]:
                raise ValueError("unreviewed screenshot: " + name)
            collected[name] = data
            continue
        text = data.decode("utf-8")
        if "\0" in text or any(re.search(pattern, text) for pattern in RULES):
            raise ValueError("sensitive pattern or binary in " + name)
        if any(word.casefold() in text.casefold() for word in deny):
            raise ValueError("private marker in " + name)
        collected[name] = data
    if collected.keys() != set(FILES):
        raise ValueError("missing required source files")
    return collected


def build(output, deny_file=None):
    if ROOT in output.resolve().parents or output.exists() or output.is_symlink():
        raise ValueError("choose a new archive path outside the project")
    deny = []
    if deny_file:
        if ROOT in deny_file.resolve().parents:
            raise ValueError("keep private markers outside the source tree")
        deny = [x.strip() for x in deny_file.read_text().splitlines() if x.strip()]
    files = collect(ROOT, deny)
    with zipfile.ZipFile(output, mode="x") as z:
        for name in FILES:
            data = files[name]
            info = zipfile.ZipInfo("AgentPanes/" + name)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | (0o755 if data.startswith(b"#!") else 0o644)) << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(output) as z:
        if len(z.namelist()) != len(files) or any(z.read("AgentPanes/" + n) != data for n, data in files.items()):
            raise ValueError("archive verification failed")
    print(f"Verified {len(files)-len(SCREENSHOTS)} source files and {len(SCREENSHOTS)} reviewed screenshots.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--deny-file", type=Path)
    args = parser.parse_args()
    try:
        build(args.output, args.deny_file)
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from exc
