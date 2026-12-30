#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fetch and build one immutable public Longreach CRT kit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
PROFILES = ("xp-x86", "xp-x64", "win7-x64-mingw13")


def pin(record):
    revision = record["revision"]
    if not isinstance(revision, str) or not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("A published full Longreach CRT commit is required")
    if record["repository"] != "https://github.com/OpenKaryon/longreach-crt.git":
        raise ValueError("Expected the public Longreach CRT source repository")
    return revision


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def fetch(record, root):
    revision = pin(record)
    root.mkdir(exist_ok=False, parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    subprocess.run(["git", "-C", str(root), "fetch", "--depth=1", record["repository"], revision],
                   check=True, env=env)
    subprocess.run(["git", "-C", str(root), "checkout", "--detach", "FETCH_HEAD"], check=True)
    if git(root, "rev-parse", "HEAD") != revision or git(root, "status", "--porcelain"):
        raise ValueError("CRT checkout does not match the clean pinned revision")


def build(record, source, output, profile):
    revision = pin(record)
    if git(source, "rev-parse", "HEAD") != revision or git(source, "status", "--porcelain"):
        raise ValueError("CRT sources differ from the pin")
    work = output.parent / (output.name + "-build")
    if output.exists() or work.exists():
        raise ValueError("CRT kit output and build directories must be new")
    env = dict(os.environ, LLVM_BIN="/opt/llvm-21/bin", PYTHONDONTWRITEBYTECODE="1")
    subprocess.run(["python3", "-B", "tools/build.py", "--output", str(work), "--target", profile],
                   cwd=source, env=env, check=True)
    kit = work / "h5-libs" / profile
    if profile == "xp-x64":
        subprocess.run(["python3", "-B", "tools/wcsnlen.py", "--output", str(work),
                        "--target", profile], cwd=source, env=env, check=True)
        adapter = work / "wcsnlen" / profile / "longreach-h5-wcsnlen.lib"
        expected = record["wcsnlen_sha256"]
        if hashlib.sha256(adapter.read_bytes()).hexdigest() != expected:
            raise ValueError("XP x64 wcsnlen adapter changed")
        shutil.copyfile(adapter, kit / adapter.name)
    subprocess.run(["python3", "-B", str(HERE / "abi/inspect_h5.py"), profile, str(kit)], check=True)
    shutil.copytree(kit, output)
    evidence = dict(repository=record["repository"], revision=revision, profile=profile,
                    manifest_sha256=hashlib.sha256((kit / "libraries.json").read_bytes()).hexdigest())
    (output / "source.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("fetch", "build"))
    parser.add_argument("--source", type=Path, default=Path("/project"))
    parser.add_argument("--output", type=Path, default=Path("/opt/h5"))
    parser.add_argument("--profile", choices=PROFILES)
    parser.add_argument("--lock", type=Path, default=HERE / "crt-source.json")
    args = parser.parse_args()
    record = json.loads(args.lock.read_text())
    if args.phase == "fetch":
        fetch(record, args.source)
    else:
        if not args.profile:
            parser.error("--profile is required for build")
        build(record, args.source, args.output, args.profile)


if __name__ == "__main__":
    main()
