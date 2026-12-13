#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Reject stray patch prefixes and merge markers in Dockerfiles.

Diff data inside Docker/shell heredocs is allowed. Merge markers are rejected
everywhere. This is a source-format guard, not a complete Dockerfile parser.
"""
import argparse
from collections import deque
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
CONFLICT = re.compile(r'^\s*(?:<{7,}|>{7,}|={7,}|\|{7,})(?:\s.*)?$')
PREFIX = re.compile(r'^\s*(?:\+\S|[+-][ \t])')
INSTRUCTION_PREFIX = re.compile(r'^\s*[+-][A-Za-z]')


def heredocs(command):
    result = []
    quote = None
    index = 0
    while index < len(command):
        char = command[index]
        if char == '\\' and quote != "'":
            index += 2
            continue
        if quote:
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif command.startswith('<<<', index):
            index += 3
            continue
        elif command.startswith('<<', index):
            match = re.match(r'''<<(-?)[ \t]*(?:'([^']+)'|"([^"]+)"|([^\s;&|<>]+))''', command[index:])
            if match:
                result.append((next(v for v in match.groups()[1:] if v is not None), bool(match[1])))
                index += len(match[0])
                continue
        index += 1
    return result


def check(text):
    problems = []
    pending = deque()
    logical = []
    escape = '\\'
    for number, line in enumerate(text.splitlines(), 1):
        if CONFLICT.fullmatch(line):
            problems.append((number, 'merge conflict marker'))
        if pending:
            delimiter, tabs = pending[0]
            if (line.lstrip('\t') if tabs else line) == delimiter:
                pending.popleft()
            continue
        if not line.strip() or line.lstrip().startswith('#'):
            directive = re.fullmatch(r'\s*#\s*escape\s*=\s*([\\`])\s*', line, re.I)
            if directive:
                escape = directive[1]
            continue
        # Continued shell commands may start with options such as -D or -I.
        # Compact '+' prefixes are also rejected inside continuations.
        # Compact '-' prefixes are unambiguous at an instruction boundary.
        if PREFIX.match(line) or (not logical and INSTRUCTION_PREFIX.match(line)):
            problems.append((number, 'stray unified-diff prefix'))
        tail = line.rstrip()
        continued = tail.endswith(escape)
        logical.append(tail[:-1] if continued else line)
        if not continued:
            pending.extend(heredocs(''.join(logical)))
            logical.clear()
    if pending:
        problems.append((len(text.splitlines()), 'unterminated heredoc: ' + pending[0][0]))
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    paths = sorted(p for p in (root / 'docker').rglob('Dockerfile*') if p.is_file())
    if not paths:
        parser.error('No docker/**/Dockerfile* files found')
    failures = 0
    for path in paths:
        for line, message in check(path.read_text(encoding='utf-8-sig')):
            print(f'{path.relative_to(root).as_posix()}:{line}: {message}')
            failures += 1
    if failures:
        return 1
    print(f'Dockerfile marker guard: {len(paths)} files clean')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
